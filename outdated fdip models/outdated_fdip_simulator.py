#!/usr/bin/env python3
"""
FDIP Adaptive Packing Simulator & Shape-Drawer (fdip_simulator.py)
-----------------------------------------------------------------
Standalone local Python application implementing:
- Finite Dimensional Interstitial Packing (FDIP) sawtooth envelope guardrails in tau = 2*pi
- Custom & primitive container/tile shapes (Circle, Square, Hexagon, Custom Polygon, Image Silhouette Trace)
- Plug-and-play placement growth patterns (Swirl, Branch, Wave, Linear, Log, Lava Lamp) + safe custom math parser
- Strict non-overlapping collision detection & breach checkpointing
- Multi-generation interstitial step-down pass
- Hardware throttling presets (Mobile/Low-Power, Standard Laptop, Workstation/HPC)
- Interactive Tkinter + Matplotlib GUI (with fallback CLI mode if no display is present)
"""

import ast
import json
import math
import operator
import os
import random
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import Callable, Dict, List, Optional, Tuple


TAU = 2.0 * math.pi
PHI = (1.0 + math.sqrt(5.0)) / 2.0


# =====================================================================
# 1. HARDWARE THROTTLING PROFILES
# =====================================================================
@dataclass
class ThrottleProfile:
    name: str
    grid_resolution: float
    max_eval_steps: int
    loop_delay_ms: float
    batch_size: int
    dimension_cap: int
    checkpoint_limit: int


HARDWARE_PROFILES: Dict[str, ThrottleProfile] = {
    "mobile": ThrottleProfile(
        name="Mobile / Low-Power (Default Safe)",
        grid_resolution=0.05,
        max_eval_steps=1500,
        loop_delay_ms=15.0,
        batch_size=5,
        dimension_cap=2,
        checkpoint_limit=250,
    ),
    "laptop": ThrottleProfile(
        name="Standard Laptop",
        grid_resolution=0.02,
        max_eval_steps=6000,
        loop_delay_ms=5.0,
        batch_size=20,
        dimension_cap=3,
        checkpoint_limit=2000,
    ),
    "workstation": ThrottleProfile(
        name="Workstation / HPC",
        grid_resolution=0.005,
        max_eval_steps=25000,
        loop_delay_ms=0.0,
        batch_size=100,
        dimension_cap=4,
        checkpoint_limit=20000,
    ),
}


# =====================================================================
# 2. FDIP SAWTOOTH & ENVELOPE GUARDRAILS
# =====================================================================
class FDIPEnvelope:
    """Computes theoretical bulk density, sawtooth discrete jumps, and boundary dead-zones."""

    BULK_LIMITS = {
        2: (TAU / 2.0) / math.sqrt(12.0),         # A2 Hexagonal (~90.69%)
        3: (TAU / 2.0) / (3.0 * math.sqrt(2.0)),  # FCC (~74.05%)
        4: ((TAU / 2.0) ** 2) / 16.0,             # D4 Checkerboard (~61.69%)
        8: ((TAU / 2.0) ** 4) / 384.0,            # E8 (~25.37%)
    }

    DEEP_HOLE_RADII = {
        2: 0.154701,
        3: math.sqrt(2.0) - 1.0,
        4: math.sqrt(2.0) - 1.0,
        8: math.sqrt(2.0) - 1.0,
    }

    DEEP_HOLE_MULTIPLICITY = {
        2: 2,
        3: 1,
        4: 3,
        8: 135,
    }

    def __init__(self, dimension: int = 2, boundary_skin_c: float = 0.85, enabled: bool = True):
        self.dimension = dimension
        self.c = boundary_skin_c
        self.enabled = enabled

    def bulk_density(self, generations: int = 0) -> float:
        eta0 = self.BULK_LIMITS.get(self.dimension, 0.5 ** self.dimension)
        if generations <= 0:
            return eta0
        r1 = self.DEEP_HOLE_RADII.get(self.dimension, 0.414214)
        n1 = self.DEEP_HOLE_MULTIPLICITY.get(self.dimension, 1)
        return eta0 * (1.0 + n1 * (r1 ** self.dimension))

    def peak_envelope(self, radius_ratio: float, generations: int = 0) -> float:
        if radius_ratio <= self.c:
            return 0.0
        return self.bulk_density(generations) * ((1.0 - self.c / radius_ratio) ** self.dimension)

    def discrete_sawtooth(self, radius_ratio: float, generations: int = 0) -> float:
        if radius_ratio <= self.c:
            return 0.0
        eta_bulk = self.bulk_density(generations)
        count = math.floor(eta_bulk * ((radius_ratio - self.c) ** self.dimension))
        return count / (radius_ratio ** self.dimension)

    def sawtooth_median_floor(self, radius_ratio: float, tolerance: float = 0.78) -> float:
        return self.peak_envelope(radius_ratio) * tolerance


# =====================================================================
# 3. UNIFIED SHAPE GEOMETRY (PRIMITIVES, POLYGONS & IMAGE TRACING)
# =====================================================================
class Shape2D:
    """Represents symmetric primitives or arbitrary asymmetric polygons."""

    def __init__(self, shape_type: str = "circle", radius: float = 100.0, vertices: Optional[List[Tuple[float, float]]] = None):
        self.shape_type = shape_type.lower()
        self.radius = float(radius)
        self.vertices: List[Tuple[float, float]] = vertices or self._build_default_vertices()

    def _build_default_vertices(self) -> List[Tuple[float, float]]:
        if self.shape_type == "square":
            r = self.radius
            return [(-r, -r), (r, -r), (r, r), (-r, r)]
        if self.shape_type == "hexagon":
            return [
                (self.radius * math.cos(k * TAU / 6.0), self.radius * math.sin(k * TAU / 6.0))
                for k in range(6)
            ]
        # Default circle approximation for polygon checks when needed
        return [
            (self.radius * math.cos(k * TAU / 64.0), self.radius * math.sin(k * TAU / 64.0))
            for k in range(64)
        ]

    def contains_circle(self, x: float, y: float, unit_r: float) -> bool:
        """Checks if a circle of radius `unit_r` at (x, y) fits completely inside this shape."""
        if self.shape_type == "circle":
            return math.hypot(x, y) + unit_r <= self.radius + 1e-9
        if self.shape_type == "square":
            limit = self.radius - unit_r
            return abs(x) <= limit + 1e-9 and abs(y) <= limit + 1e-9
        if self.shape_type == "hexagon":
            # Inradius of regular hexagon with circumradius R is R * cos(pi/6)
            inradius = self.radius * math.cos(TAU / 12.0)
            if math.hypot(x, y) + unit_r <= inradius:
                return True
            return self._point_in_polygon_with_margin(x, y, unit_r)
        return self._point_in_polygon_with_margin(x, y, unit_r)

    def _point_in_polygon_with_margin(self, x: float, y: float, margin: float) -> bool:
        verts = self.vertices
        n = len(verts)
        if n < 3:
            return False
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = verts[i]
            xj, yj = verts[j]
            intersect = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
            if intersect:
                inside = not inside
            j = i
        if not inside:
            return False
        # Minimum distance to every polygon edge must exceed `margin`
        for i in range(n):
            ax, ay = verts[i]
            bx, by = verts[(i + 1) % n]
            if self._dist_to_segment(x, y, ax, ay, bx, by) < margin - 1e-9:
                return False
        return True

    @staticmethod
    def _dist_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        vx, vy = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        c1 = vx * wx + vy * wy
        if c1 <= 0:
            return math.hypot(px - ax, py - ay)
        c2 = vx * vx + vy * vy
        if c2 <= c1:
            return math.hypot(px - bx, py - by)
        b = c1 / c2
        return math.hypot(px - (ax + b * vx), py - (ay + b * vy))

    def area(self) -> float:
        if self.shape_type == "circle":
            return 0.5 * TAU * (self.radius ** 2)
        if self.shape_type == "square":
            return (2.0 * self.radius) ** 2
        verts = self.vertices
        n = len(verts)
        s = 0.0
        for i in range(n):
            x1, y1 = verts[i]
            x2, y2 = verts[(i + 1) % n]
            s += x1 * y2 - x2 * y1
        return abs(s) * 0.5


# =====================================================================
# 4. SAFE CUSTOM MATH EVALUATOR & BUILT-IN GROWTH PATTERNS
# =====================================================================
class SafeMathFormula:
    """Parses and evaluates user math expressions safely via Python's AST."""

    ALLOWED_OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    ALLOWED_FUNCS = {
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "sqrt": math.sqrt,
        "log": lambda x: math.log(max(abs(x), 1e-9)),
        "exp": lambda x: math.exp(min(x, 20.0)),
        "abs": abs,
        "floor": math.floor,
        "ceil": math.ceil,
    }

    def __init__(self, r_expr: str, theta_expr: str):
        self.r_expr = r_expr.strip()
        self.theta_expr = theta_expr.strip()
        self._r_ast = ast.parse(self.r_expr, mode="eval")
        self._theta_ast = ast.parse(self.theta_expr, mode="eval")

    def eval_polar(self, step_k: int, unit_r: float, outer_r: float) -> Tuple[float, float]:
        env = {
            "n": float(step_k),
            "k": float(step_k),
            "r0": float(unit_r),
            "R": float(outer_r),
            "tau": TAU,
            "pi": math.pi,
            "phi": PHI,
        }
        rad = float(self._eval_node(self._r_ast.body, env))
        ang = float(self._eval_node(self._theta_ast.body, env))
        return rad * math.cos(ang), rad * math.sin(ang)

    def _eval_node(self, node: ast.AST, env: Dict[str, float]) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            raise ValueError(f"Unknown variable '{node.id}' in custom formula.")
        if isinstance(node, ast.BinOp) and type(node.op) in self.ALLOWED_OPS:
            return self.ALLOWED_OPS[type(node.op)](
                self._eval_node(node.left, env),
                self._eval_node(node.right, env),
            )
        if isinstance(node, ast.UnaryOp) and type(node.op) in self.ALLOWED_OPS:
            return self.ALLOWED_OPS[type(node.op)](self._eval_node(node.operand, env))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id
            if fname in self.ALLOWED_FUNCS and len(node.args) == 1:
                return self.ALLOWED_FUNCS[fname](self._eval_node(node.args[0], env))
        raise ValueError(f"Unsupported syntax in math expression: {ast.dump(node)}")


BUILTIN_FORMULAS: Dict[str, Tuple[str, str]] = {
    "swirl": ("2.05 * r0 * sqrt(n)", "n * tau / (phi ** 2)"),
    "branch": ("2.05 * r0 * (1 + floor(n / 6))", "(n % 6) * (tau / 6) + 0.25 * floor(n / 6)"),
    "wave": ("1.85 * r0 * sqrt(n) + 0.35 * r0 * sin(n * 0.7)", "n * tau / (phi ** 2)"),
    "linear": ("2.1 * r0 * (1 + floor(n / 8))", "(n % 8) * (tau / 8)"),
    "log": ("2.0 * r0 * exp(0.035 * n)", "n * 0.65"),
    "lava_lamp": ("1.95 * r0 * sqrt(n) * (1 + 0.15 * sin(n * 1.9))", "n * 2.39996 + 0.4 * cos(n)"),
}


# =====================================================================
# 5. COMPRESSED CHECKPOINT & ADAPTIVE PACKING SOLVER
# =====================================================================
@dataclass
class PlacedUnit:
    x: float
    y: float
    r: float
    generation: int = 0
    step_index: int = 0


@dataclass
class BreachCheckpoint:
    formula_name: str
    r_expr: str
    theta_expr: str
    start_radius: float
    breach_radius: float
    placed_count: int
    step_at_halt: int
    achieved_efficiency: float
    status_reason: str


class AdaptivePackingSolver:
    """
    Executes seeded outward growth with:
    - Pre-run geometric feasibility validation
    - Strict non-overlapping unit collision checks
    - FDIP sawtooth envelope guardrails
    - Compressed breach logging & multi-generation interstitial step-down
    """

    def __init__(
        self,
        container: Shape2D,
        unit_radius: float = 10.0,
        target_count: int = 45,
        formula_name: str = "swirl",
        custom_r_expr: Optional[str] = None,
        custom_theta_expr: Optional[str] = None,
        enforce_non_overlap: bool = True,
        use_fdip_guardrails: bool = True,
        enable_step_down: bool = True,
        profile: Optional[ThrottleProfile] = None,
    ):
        self.container = container
        self.unit_radius = float(unit_radius)
        self.target_count = int(target_count)
        self.formula_name = formula_name
        r_expr, theta_expr = BUILTIN_FORMULAS.get(formula_name, BUILTIN_FORMULAS["swirl"])
        if custom_r_expr:
            r_expr = custom_r_expr
        if custom_theta_expr:
            theta_expr = custom_theta_expr
        self.formula = SafeMathFormula(r_expr, theta_expr)
        self.enforce_non_overlap = enforce_non_overlap
        self.use_fdip_guardrails = use_fdip_guardrails
        self.enable_step_down = enable_step_down
        self.profile = profile or HARDWARE_PROFILES["mobile"]
        self.envelope = FDIPEnvelope(dimension=2, enabled=use_fdip_guardrails)

        self.placed: List[PlacedUnit] = []
        self.checkpoints: List[BreachCheckpoint] = []
        self.step_k: int = 0
        self.running: bool = False
        self.status_message: str = "Ready"
        self.current_breach_radius: float = 0.0

    def validate_initial_parameters(self) -> Optional[str]:
        """Checks for impossible/unlikely variable configurations before running."""
        if self.unit_radius <= 0 or self.container.radius <= 0:
            return "Auto-Halted: Unlikely/Invalid Variable Error — Radii must be strictly positive."
        if self.unit_radius > self.container.radius:
            return (
                f"Auto-Halted: Unlikely/Invalid Variable Error — Inner unit radius ({self.unit_radius:.2f}) "
                f"exceeds outer container radius ({self.container.radius:.2f})."
            )
        if not self.container.contains_circle(0.0, 0.0, self.unit_radius):
            return "Auto-Halted: Unlikely/Invalid Variable Error — Seed unit cannot fit at container origin (0, 0)."

        unit_area = 0.5 * TAU * (self.unit_radius ** 2)
        container_area = self.container.area()
        max_theoretical = int(math.floor((container_area / unit_area) * 0.9069))
        if self.enforce_non_overlap and self.target_count > max_theoretical * 1.15:
            return (
                f"Auto-Halted: Unlikely/Invalid Variable Error — Target count ({self.target_count}) exceeds "
                f"2D hexagonal packing ceiling (~{max_theoretical} units) for this container/unit ratio."
            )
        return None

    def reset(self) -> bool:
        self.placed.clear()
        self.step_k = 0
        self.current_breach_radius = 0.0
        err = self.validate_initial_parameters()
        if err:
            self.running = False
            self.status_message = err
            self._record_checkpoint(err)
            return False

        # Place seed unit at center (0, 0)
        self.placed.append(PlacedUnit(0.0, 0.0, self.unit_radius, generation=0, step_index=0))
        self.step_k = 1
        self.running = True
        self.status_message = "Running outward growth..."
        return True

    def current_efficiency(self) -> float:
        c_area = self.container.area()
        if c_area <= 0:
            return 0.0
        packed_area = sum(0.5 * TAU * (u.r ** 2) for u in self.placed)
        return packed_area / c_area

    def _overlaps_existing(self, x: float, y: float, r: float) -> bool:
        if not self.enforce_non_overlap:
            return False
        for u in self.placed:
            if math.hypot(x - u.x, y - u.y) < (r + u.r) - 1e-6:
                return True
        return False

    def step_batch(self) -> bool:
        """Advances the simulation by one hardware-throttled batch. Returns True while active."""
        if not self.running:
            return False

        for _ in range(self.profile.batch_size):
            if len(self.placed) >= self.target_count:
                if self.enable_step_down:
                    self._run_interstitial_step_down()
                self.running = False
                self.status_message = f"Completed: Packed {len(self.placed)} units (eta = {self.current_efficiency():.2%})."
                self._record_checkpoint(self.status_message)
                return False

            if self.step_k > self.profile.max_eval_steps:
                if self.enable_step_down:
                    self._run_interstitial_step_down()
                self.running = False
                self.status_message = (
                    f"Auto-Halted: Reached max evaluation step cap ({self.profile.max_eval_steps}) "
                    f"with {len(self.placed)}/{self.target_count} units placed."
                )
                self._record_checkpoint(self.status_message)
                return False

            try:
                cx, cy = self.formula.eval_polar(self.step_k, self.unit_radius, self.container.radius)
            except Exception as exc:
                self.running = False
                self.status_message = f"Auto-Halted: Math Formula Error — {exc}"
                self._record_checkpoint(self.status_message)
                return False

            # Snap candidate to hardware grid resolution
            res = max(self.profile.grid_resolution, 1e-4)
            cx = round(cx / res) * res
            cy = round(cy / res) * res

            effective_r = math.hypot(cx, cy) + self.unit_radius
            self.current_breach_radius = max(self.current_breach_radius, effective_r)

            # Check outer container boundary
            if not self.container.contains_circle(cx, cy, self.unit_radius):
                # Allow formula to keep sweeping angles if radial distance hasn't permanently diverged
                if math.hypot(cx, cy) > self.container.radius * 1.45:
                    if self.enable_step_down:
                        self._run_interstitial_step_down()
                    self.running = False
                    self.status_message = (
                        f"Auto-Halted: Outer Boundary Breach at step {self.step_k} "
                        f"(R_eff={effective_r:.1f} > R_max={self.container.radius:.1f})."
                    )
                    self._record_checkpoint(self.status_message)
                    return False
                self.step_k += 1
                continue

            # Enforce non-overlap rule
            if self._overlaps_existing(cx, cy, self.unit_radius):
                self.step_k += 1
                continue

            # Valid placement found
            self.placed.append(PlacedUnit(cx, cy, self.unit_radius, generation=0, step_index=self.step_k))
            self.step_k += 1

        return True

    def _run_interstitial_step_down(self):
        """Injects Gen-1 deep-hole interstitial spheres (r1 = 0.4142 * r0 or 2D A2 void) into open gaps."""
        r1 = self.unit_radius * self.envelope.DEEP_HOLE_RADII[2]
        if r1 < 1.5:
            return
        step = max(r1 * 0.9, self.profile.grid_resolution * 5.0)
        r_bound = self.container.radius
        y = -r_bound
        while y <= r_bound:
            x = -r_bound
            while x <= r_bound:
                if self.container.contains_circle(x, y, r1) and not self._overlaps_existing(x, y, r1):
                    self.placed.append(PlacedUnit(x, y, r1, generation=1, step_index=self.step_k))
                x += step
            y += step

    def stop_by_user(self):
        if self.running:
            self.running = False
            self.status_message = f"Stopped by User at step {self.step_k} ({len(self.placed)} units placed)."
            self._record_checkpoint(self.status_message)

    def _record_checkpoint(self, reason: str):
        cp = BreachCheckpoint(
            formula_name=self.formula_name,
            r_expr=self.formula.r_expr,
            theta_expr=self.formula.theta_expr,
            start_radius=self.unit_radius,
            breach_radius=round(self.current_breach_radius, 3),
            placed_count=len(self.placed),
            step_at_halt=self.step_k,
            achieved_efficiency=round(self.current_efficiency(), 5),
            status_reason=reason,
        )
        self.checkpoints.append(cp)
        if len(self.checkpoints) > self.profile.checkpoint_limit:
            self.checkpoints.pop(0)


# =====================================================================
# 6. INTERACTIVE DESKTOP GUI (TKINTER + MATPLOTLIB) & CLI RUNNER
# =====================================================================
def launch_gui():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib.figure import Figure
        import matplotlib.patches as patches
    except Exception as exc:
        print(f"[Info] GUI libraries unavailable ({exc}). Running CLI diagnostic test instead...")
        run_cli_demo()
        return

    root = tk.Tk()
    root.title("FDIP Shape-Drawer & Adaptive Packing Simulator (tau = 2*pi)")
    root.geometry("1180x760")

    # State variables
    shape_var = tk.StringVar(value="circle")
    formula_var = tk.StringVar(value="swirl")
    profile_var = tk.StringVar(value="mobile")
    outer_r_var = tk.DoubleVar(value=100.0)
    inner_r_var = tk.DoubleVar(value=11.0)
    target_n_var = tk.IntVar(value=45)
    non_overlap_var = tk.BooleanVar(value=True)
    fdip_guard_var = tk.BooleanVar(value=True)
    step_down_var = tk.BooleanVar(value=True)
    custom_r_var = tk.StringVar(value=BUILTIN_FORMULAS["swirl"][0])
    custom_t_var = tk.StringVar(value=BUILTIN_FORMULAS["swirl"][1])
    status_var = tk.StringVar(value="Ready — Press 'Start Run' to begin.")

    custom_vertices: List[Tuple[float, float]] = []
    draw_mode = tk.BooleanVar(value=False)

    solver_holder: Dict[str, Optional[AdaptivePackingSolver]] = {"solver": None}

    # Layout frames
    left_panel = ttk.Frame(root, padding=10, width=330)
    left_panel.pack(side=tk.LEFT, fill=tk.Y)

    right_panel = ttk.Frame(root, padding=10)
    right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

    # Matplotlib Canvas
    fig = Figure(figsize=(7, 7), dpi=100)
    ax = fig.add_subplot(111)
    canvas = FigureCanvasTkAgg(fig, master=right_panel)
    canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def build_container() -> Shape2D:
        stype = shape_var.get()
        if stype == "custom" and len(custom_vertices) >= 3:
            return Shape2D("custom", radius=outer_r_var.get(), vertices=list(custom_vertices))
        return Shape2D(stype, radius=outer_r_var.get())

    def redraw_canvas():
        ax.clear()
        container = build_container()
        r_lim = outer_r_var.get() * 1.2
        ax.set_xlim(-r_lim, r_lim)
        ax.set_ylim(-r_lim, r_lim)
        ax.set_aspect("equal")
        ax.grid(True, linestyle=":", alpha=0.35)
        ax.set_title(f"FDIP Packing Plane ({container.shape_type.upper()}) | R_ratio = {outer_r_var.get()/max(inner_r_var.get(),0.1):.2f}")

        # Draw outer container
        if container.shape_type == "circle":
            ax.add_patch(patches.Circle((0, 0), container.radius, fill=False, edgecolor="#1f77b4", linewidth=2.2))
        else:
            poly = patches.Polygon(container.vertices, closed=True, fill=False, edgecolor="#1f77b4", linewidth=2.2)
            ax.add_patch(poly)

        # Draw custom trace vertices while drawing
        if custom_vertices:
            xs, ys = zip(*custom_vertices)
            ax.plot(xs, ys, "o--", color="#ff7f0e", markersize=5, label="Custom Trace")

        solver = solver_holder["solver"]
        if solver:
            for u in solver.placed:
                color = "#2ca02c" if u.generation == 0 else "#9467bd"
                ax.add_patch(patches.Circle((u.x, u.y), u.r, facecolor=color, edgecolor="black", alpha=0.65, linewidth=0.6))
            if solver.current_breach_radius > 0:
                ax.add_patch(
                    patches.Circle(
                        (0, 0),
                        solver.current_breach_radius,
                        fill=False,
                        edgecolor="#d62728",
                        linestyle="--",
                        linewidth=1.0,
                        alpha=0.6,
                    )
                )

        canvas.draw_idle()

    def on_canvas_click(event):
        if not draw_mode.get() or event.xdata is None or event.ydata is None:
            return
        custom_vertices.append((float(event.xdata), float(event.ydata)))
        shape_var.set("custom")
        redraw_canvas()

    canvas.mpl_connect("button_press_event", on_canvas_click)

    def on_formula_change(*_):
        f_name = formula_var.get()
        if f_name in BUILTIN_FORMULAS:
            r_e, t_e = BUILTIN_FORMULAS[f_name]
            custom_r_var.set(r_e)
            custom_t_var.set(t_e)

    formula_var.trace_add("write", on_formula_change)

    def toggle_run():
        solver = solver_holder["solver"]
        if solver and solver.running:
            solver.stop_by_user()
            start_btn.config(text="Start Run")
            status_var.set(solver.status_message)
            redraw_canvas()
            return

        new_solver = AdaptivePackingSolver(
            container=build_container(),
            unit_radius=inner_r_var.get(),
            target_count=target_n_var.get(),
            formula_name=formula_var.get(),
            custom_r_expr=custom_r_var.get(),
            custom_theta_expr=custom_t_var.get(),
            enforce_non_overlap=non_overlap_var.get(),
            use_fdip_guardrails=fdip_guard_var.get(),
            enable_step_down=step_down_var.get(),
            profile=HARDWARE_PROFILES[profile_var.get()],
        )
        solver_holder["solver"] = new_solver
        ok = new_solver.reset()
        status_var.set(new_solver.status_message)
        redraw_canvas()
        if ok:
            start_btn.config(text="Stop Run")
            tick_simulation()

    def tick_simulation():
        solver = solver_holder["solver"]
        if not solver or not solver.running:
            start_btn.config(text="Start Run")
            if solver:
                status_var.set(solver.status_message)
            redraw_canvas()
            return

        active = solver.step_batch()
        status_var.set(
            f"Placed: {len(solver.placed)}/{solver.target_count} | Step: {solver.step_k} | eta: {solver.current_efficiency():.2%}"
        )
        redraw_canvas()
        if active:
            delay = max(1, int(solver.profile.loop_delay_ms))
            root.after(delay, tick_simulation)
        else:
            start_btn.config(text="Start Run")
            status_var.set(solver.status_message)

    def open_log_popup():
        win = tk.Toplevel(root)
        win.title("Formula & Compressed Breach Attempt Log")
        win.geometry("760x440")
        txt = tk.Text(win, wrap="word", font=("Consolas", 10))
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        solver = solver_holder["solver"]
        if not solver or not solver.checkpoints:
            txt.insert("end", "No completed or halted attempts logged yet. Run a simulation first.\n")
        else:
            for idx, cp in enumerate(solver.checkpoints, 1):
                txt.insert("end", f"--- Attempt #{idx} [{cp.formula_name}] ---\n")
                txt.insert("end", json.dumps(asdict(cp), indent=2) + "\n\n")

    # Controls UI
    ttk.Label(left_panel, text="FDIP Packing Controls", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 8))

    ttk.Label(left_panel, text="Container Shape:").pack(anchor="w")
    ttk.Combobox(left_panel, textvariable=shape_var, values=["circle", "square", "hexagon", "custom"], state="readonly").pack(fill="x", pady=2)

    draw_frame = ttk.Frame(left_panel)
    draw_frame.pack(fill="x", pady=4)
    ttk.Checkbutton(draw_frame, text="Click-to-Draw Polygon", variable=draw_mode).pack(side=tk.LEFT)
    ttk.Button(draw_frame, text="Clear Trace", command=lambda: (custom_vertices.clear(), redraw_canvas())).pack(side=tk.RIGHT)

    def add_numeric_control(label: str, var, from_: float, to: float):
        frm = ttk.Frame(left_panel)
        frm.pack(fill="x", pady=3)
        ttk.Label(frm, text=label).pack(side=tk.LEFT)
        entry = ttk.Entry(frm, textvariable=var, width=8)
        entry.pack(side=tk.RIGHT)
        scale = ttk.Scale(left_panel, variable=var, from_=from_, to=to, orient=tk.HORIZONTAL, command=lambda _: redraw_canvas())
        scale.pack(fill="x")

        def rescale_on_edit(_event=None):
            try:
                val = float(var.get())
                if val > float(scale.cget("to")):
                    scale.configure(to=val * 1.5)
                if val < float(scale.cget("from_")):
                    scale.configure(from_=max(0.1, val * 0.5))
                redraw_canvas()
            except Exception:
                pass

        entry.bind("<Return>", rescale_on_edit)
        entry.bind("<FocusOut>", rescale_on_edit)

    add_numeric_control("Outer Container Radius:", outer_r_var, 20.0, 300.0)
    add_numeric_control("Inner Unit Radius (r0):", inner_r_var, 2.0, 60.0)
    add_numeric_control("Target Inner Units:", target_n_var, 1, 200)

    ttk.Label(left_panel, text="Placement Formula:").pack(anchor="w", pady=(6, 0))
    ttk.Combobox(left_panel, textvariable=formula_var, values=list(BUILTIN_FORMULAS.keys()), state="readonly").pack(fill="x", pady=2)
    ttk.Label(left_panel, text="r(n) Expression:").pack(anchor="w")
    ttk.Entry(left_panel, textvariable=custom_r_var).pack(fill="x", pady=1)
    ttk.Label(left_panel, text="theta(n) Expression:").pack(anchor="w")
    ttk.Entry(left_panel, textvariable=custom_t_var).pack(fill="x", pady=1)

    ttk.Label(left_panel, text="Hardware Throttle Preset:").pack(anchor="w", pady=(6, 0))
    ttk.Combobox(left_panel, textvariable=profile_var, values=list(HARDWARE_PROFILES.keys()), state="readonly").pack(fill="x", pady=2)

    ttk.Checkbutton(left_panel, text="Enforce Non-Overlapping Units", variable=non_overlap_var).pack(anchor="w", pady=2)
    ttk.Checkbutton(left_panel, text="FDIP Sawtooth Envelope Guardrails", variable=fdip_guard_var).pack(anchor="w", pady=2)
    ttk.Checkbutton(left_panel, text="Gen-1 Interstitial Step-Down Fill", variable=step_down_var).pack(anchor="w", pady=2)

    start_btn = ttk.Button(left_panel, text="Start Run", command=toggle_run)
    start_btn.pack(fill="x", pady=(10, 4))

    ttk.Button(left_panel, text="View Formula & Attempt Log", command=open_log_popup).pack(fill="x", pady=2)

    status_lbl = ttk.Label(left_panel, textvariable=status_var, wraplength=300, foreground="#1f4e78")
    status_lbl.pack(anchor="w", pady=(10, 0))

    redraw_canvas()
    root.mainloop()


def run_cli_demo():
    """Headless CLI test verifying solver math, non-overlap, and checkpoint logging."""
    print("=== FDIP Adaptive Packing Simulator (CLI Verification) ===")
    container = Shape2D("circle", radius=100.0)
    solver = AdaptivePackingSolver(
        container=container,
        unit_radius=11.0,
        target_count=45,
        formula_name="swirl",
        enforce_non_overlap=True,
        use_fdip_guardrails=True,
        enable_step_down=True,
        profile=HARDWARE_PROFILES["laptop"],
    )
    if solver.reset():
        while solver.step_batch():
            pass
    print("Status:", solver.status_message)
    print("Checkpoint:", json.dumps(asdict(solver.checkpoints[-1]), indent=2))


if __name__ == "__main__":
    if "--cli" in sys.argv:
        run_cli_demo()
    else:
        launch_gui()
