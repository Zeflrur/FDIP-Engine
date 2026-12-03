# FDIP Kernel Contracts (K1.8)

**Status:** design-approved 2026-12-01 (design Sessions 1-4). Nothing in this document is implemented in 0.3.1. Targets: K1 plus K1.6/K1.7 in v0.4.0, K2 in v0.4.5, K3 in v0.5.0, K5 in v0.5.5, K4 in v0.6.0.
**Maintainer:** Zeflrur. **Assistance:** Claude (Anthropic). **Plan of record:** `ROADMAP.md`.

This is a schema and contract reference. It contains data shapes and rules only, no implementation code. Schemas are written in TypeScript-flavoured pseudo-types for readability.

**Tags used below**
- **[F] Frozen:** approved as written in the design sessions.
- **[P] Proposed detail:** derived from approved text to make a contract complete. Confirm it when implementing; changing a [P] item before its first release needs no `schemaVersion` bump.

**Includes** the approved deltas D1 (build and brand provenance, section 10.11) and D2 (polyglot server and quantum bridge, section 9.4), approved 2026-12-01, and the v0.8.0 to v1.0.0 additions (sections 14 to 18), approved 2026-12-03.

## Contents
0. Conventions · 1. Data model · 2. Containers · 3. Geometry · 4. Projectors and scenes · 5. Pipeline · 6. Solver driver · 7. Constraint energy · 8. Blueprint, effective fit, event log · 9. Scale-out interfaces · 10. Plugin runtime and verification · 11. Legacy mapping · 12. Codes · 13. Open parameters · 14. Block IR · 15. Lessons · 16. Scheduling and streaming · 17. Community exchange · 18. Compatibility and extension points · Integrated deltas · Change log

---

## 0. Conventions

### 0.1 Versioning [F]
- Every schema carries `schemaVersion` (integer). Providers and handlers carry `apiVersion`.
- Changes are additive. New fields are optional, and consumers ignore unknown fields.
- A breaking change bumps `schemaVersion` and ships a `migrate` step and a test vector.
- A `schemaVersion` greater than the engine's is rejected with a clear message.

### 0.2 Data rules [F]
- All public data is plain JSON: no functions, typed arrays, `NaN`, `Infinity` or `-0`. `-0` is canonicalized to `0`.
- Integers must be at most 2^53.
- `PackBuffer` (section 9.2) is the only typed-array exception. It is a derived snapshot and never a source of truth.
- Coordinates are finite with `|c| <= 1e9`. `params` is plain JSON of depth at most 4.
- Dimension is an integer from 1 to 32.
- Kernel storage may be structure-of-arrays internally. Hooks see logical `Unit` objects built lazily.

### 0.3 Sign convention [F]
Positive means free slack, everywhere.
- Unit pair: `clearance(a, b)` is positive for a gap, zero when touching, negative for penetration depth.
- Unit in container: `containerClearance` is positive for margin inside, negative for protrusion.
- A pair is valid iff `clearance >= tolerance`. A negative tolerance allows overlap.

### 0.4 Determinism and purity [F]
- Providers and handlers are pure: no `Date`, no `Math.random`, no globals.
- Randomness comes only from the kernel-supplied seeded stream `ctx.rng`. Each handler gets its own stream derived from `(seed, attemptIndex, step, pluginId)`, so adding a plugin never shifts another plugin's numbers.
- Pairs are always queried in canonical order (lower `id` first). Sums run in creation order. Nothing may depend on `Map` iteration order.
- Providers must be symmetric: `clearance(a, b)` equals `clearance(b, a)` within 1e-12 relative.

### 0.5 Patches, never mutation [F]
Plugins return patches and never mutate live state. Patches are atomic. State is frozen once at Finalize, never deep-frozen per hook call.

### 0.6 Hashing [F]
- Canonical form: RFC 8785 JSON Canonicalization. `NaN` and `Infinity` are forbidden; a metric that would be non-finite becomes `null` with a warning code.
- Hash: SHA-256, hex, using a small bundled pure-JS implementation (so `file://` builds do not depend on `crypto.subtle`).
- Hashes are byte-exact only within one engine build. Cross-engine trust comes from recompute-and-compare within epsilon (default 1e-9), because transcendental `Math` functions are not guaranteed bit-identical across engines.
- The Python launcher and CI must implement the same canonicalization, pinned by shared vectors in `tests/fixtures/`.

### 0.7 Defined limits [F]

| Limit | Value |
|---|---|
| Dimension | 1 to 32 |
| Coordinate magnitude | 1e9 |
| `params` depth | 4 |
| Scene primitives | 20000 |
| Blueprint import size (default) | 50 MB |
| Event-log checkpoint | every 500 commits |
| `settle.iter` events | sampled, at most 200 per attempt |
| Plugin message size | 1 MiB; depth 16 |
| Calls in flight per plugin | 64 |
| Call timeout | 2 s default, stage-configurable up to 30 s |
| Message flood threshold | 2000 messages per second |
| UI tree | 500 nodes, 2 KB per string |
| `storage.plugin` quota | 64 KB |

Values still to be chosen at implementation are listed in section 13.

---

## 1. Data model

### 1.1 Space and Axis [F]
```text
Space { dim: int (1..32), axes: Axis[dim] }
Axis  { name: string,
        kind: 'spatial' | 'temporal' | 'abstract',
        weight: number > 0 = 1,
        unit: string | null }
```
The default metric is weighted Euclidean: axis `i` is scaled by `weight`. A temporal axis is an ordinary coordinate; its `weight` converts time into length-equivalents. Causality is not modelled. Per-unit anisotropy lives in shape params and `orientation`, not in the space.

### 1.2 Unit [F]
```text
Unit {
  id: int >= 0,                      // kernel-assigned, monotonic, never reused
  coords: number[dim],               // finite, |c| <= 1e9
  orientation: number[] | null,      // encoding set by geometry.orientation; null = canonical, identity or irrelevant
  shape: string,                     // key into geometry.shapes
  params: object                     // shape-owned plain JSON
}
ProposedUnit = Unit with id: null    // what plugin patches contain; the kernel assigns the id
```
Rules:
- A unit whose `coords.length` differs from `dim`, or that has a non-finite value, is rejected, and the whole patch with it.
- `shape` is immutable. A shape change is `remove` plus `add`.
- `canonicalize(unit)` is geometry-provided and normalizes: `-0` to `0`, shape-param defaults, and orientation. `null` equals the identity orientation. A quaternion is normalized and sign-fixed (`w >= 0`), and a zero norm is rejected. An isotropic shape with a non-null orientation is canonicalized to `null`. Canonical units are what get hashed.
- The legacy `(x, y, r)` triple maps to `coords: [x, y]`, `shape: 'disk'`, `params: { r }`, `orientation: null`.

### 1.3 UnitMeta (sidecar, keyed by id) [F]
```text
UnitMeta {
  id: int,
  index: int,                        // creation index
  gen: int,
  role: 'seed' | 'filler' | 'fixed' | 'proposed',
  tags?: string[],
  anchor: number[] | null,           // formula target position; null for units with no formula position
  moved: { [stageId]: number }       // kernel-owned and read-only: cumulative displacement per stage
}
```
Provenance lives here, not in `Unit`, so `Unit` stays canonical and hashable. `fixed` units can never be updated or removed by a patch.

---

## 2. Containers

### 2.1 Container and Region [F]
```text
Region    { kind: string, params: object, margin: number = 0 }
Container { kind: string, dim: int, params: object,
            holes: Region[] = [],        // keep-out regions: units must lie outside, plus margin
            inset: number = 0 }          // wall margin or kerf from the outer boundary
```
Rules:
- Holes must be disjoint and inside the container. This is validated at the container level. A hole entirely outside is ignored with a warning.
- `freeMeasure <= 0` fails the run with `EMPTY_FREE_SPACE`.
- Holes keep their absolute size when a container is scaled; only the outer region scales.
- The kernel assumes no connectivity of free space. Metrics report `reachableFraction`, and a solver may leave a pocket empty.
- Periodicity belongs to the container kind (for example `params.periodic`), not to the axes.

### 2.2 ContainerKind (provided by a geometry) [F]
```text
ContainerKind {
  paramsSchema,
  bounds(c) -> AABB,
  freeMeasure(c) -> number,            // n-volume net of holes
  scale(c, s) -> Container,            // powers Fit mode
  enclose?(units) -> Container,        // smallest container of this kind enclosing the units
  periods?(c) -> (number | null)[]     // gives the broadphase its wrap
}
```
Container kinds ship inside geometries. There is no separate registration API for now.

### 2.3 Default container kinds [F]
`default_circle_geometry` provides `'disk' {R}` and `'polygon' {vertices, preset?}`. Today's circle maps to `disk`; square, hexagon and custom map to `polygon`, with the preset name kept in `params.preset`. `getContainerOutline()` stays as a shim over this mapping.

---

## 3. Geometry

### 3.1 Contract [F]
```text
Geometry {
  id, apiVersion, dim, axes,
  orientation: { kind: 'none' | 'angle' | 'quaternion' | 'matrix' | 'custom', length: int },
  shapes:     { [name]: { paramsSchema, pairsWith: string[] | '*' } },
  containers: { [kind]: ContainerKind },

  // required, all pure
  validateUnit(u) -> string[]                    // error codes; [] means ok
  canonicalize(u) -> Unit
  bounds(u, margin) -> { min: number[], max: number[] }
  clearance(a, b, ctx) -> number                 // signed; ctx = { container }
  containerClearance(u, container) -> number     // includes inset, holes and hole margins
  measure(u) -> number                           // n-volume

  // optional
  logMeasure(u) -> number                        // preferred by the kernel when dim > 8
  isSeparated(a, b, tol, ctx) -> boolean         // exact fast predicate; derived from clearance if absent
  clearanceGradient(a, b, ctx) -> { a: number[], b: number[] }
  containerGradient(u, container) -> number[]    // kernel falls back to finite differences
  snapToContact(candidate, neighbors, direction, ctx) -> number[]   // coords; default circle ports today's closed form
  section(u, plane) / shadow(u, axes) / sectionContainer(c, plane) -> Primitive[]
  clearanceBatch / containerClearanceBatch       // required for isolated geometries (section 10.5)
  packSchema: { paramNames: string[] }           // numeric params exposed to PackBuffer
  exact: boolean, clearanceError: number         // declared accuracy
}
```

### 3.2 Method semantics [F]
- **`bounds(u, margin)`** is the AABB of the unit's whole keep-apart envelope, inflated by `margin`. It must cover everything that could make a pair conflict (for example a wake ellipse, not just the body). The broadphase relies on it.
- **`clearance`** is not required to be a metric. The kernel never assumes the triangle inequality. Asymmetric physics must be resolved conservatively inside the geometry (the `min` of both directions). True directed constraints wait for constraint terms (section 7).
- **`isSeparated`**, when present, is the authoritative accept/reject test and gives bit parity with legacy predicates. Without it the kernel tests `clearance >= tolerance - EPS`.
- **`snapToContact`**: without it the kernel falls back to ray bisection on `clearance`, which is not bit-identical.
- **Orientation** encodings are geometry-defined. The kernel treats an orientation as an opaque array of finite numbers.
- **Mixed shapes:** every declared shape pair must be defined. Completeness is probe-checked at registration, and a gap fails registration.
- **Periodic wrap:** `clearance` receives `ctx.container` so the geometry can use the minimum image. `validateUnit` rejects a unit whose extent is at least half a period.
- **Measure overflow:** a non-finite `measure` or `freeMeasure` makes density `null` with `MEASURE_OVERFLOW`.

### 3.3 Registration and activation [F]
- `registerGeometry(provider)`; the active geometry is chosen by `config.geometry: { id, params }`. The default is `default_circle_geometry`.
- Dimension cannot change within a session. A hot reload with the same `id` and `dim` is allowed, and the run's Blueprint records the geometry `codeHash`. A different `dim` forces a new session.
- Plugins declare `meta.dim` (default 2). The host refuses to mount a plugin whose `meta.dim` does not match the active geometry, with a clear message.

### 3.4 Broadphase [F]
A uniform grid is used only for `dim <= 3`. Higher dimensions use a kd-tree or brute force under `limits.maxPairChecks`.

### 3.5 Default geometry and parity [F]
`default_circle_geometry` has `dim: 2`, shape `'disk' {r}`, and no orientation. It is a bit-for-bit port of the 0.3.1 predicates (`overlapsExisting`, `containsCircle`, `snapToTangent`). Its `isSeparated` reproduces the legacy comparison form and epsilon exactly. A golden test pins per-pair accept/reject decisions, not just final efficiency.

### 3.6 Batch methods [P]
The names and purpose are frozen. The intended argument layout is a `PackBuffer` snapshot plus a list of index pairs, returning an array of numbers, so one round trip per step carries all candidate-versus-neighbour pairs. Confirm the exact signature when implementing K1.2.

---

## 4. Projectors and scenes

### 4.1 ViewProjector [F]
```text
ViewProjector {
  id, apiVersion,
  accepts: { dimMin: int, dimMax: int },
  controls: Control[],                           // declarative; the host renders them
  project(frozenState, controlValues, geometry) -> Scene   // pure
}
Control: axis-pair | slider | toggle | select     // kind-specific fields [P]: slider {axis?, min, max, step}; select {options}
```
- `accepts` is checked at registration and activation, never at draw time. A mismatch falls back to `default_2d_projector` (axes `[0, 1]`) with a banner.
- The default projector draws `geometry.section` or the outline for each unit.

### 4.2 Scene and Primitive [F]
```text
Scene { schemaVersion: 1, axes: [string, string], bounds, primitives: Primitive[] }   // at most 20000
Primitive {
  kind: 'circle' | 'ellipse' | 'polygon' | 'polyline' | 'point' | 'text',
  ...coordinates in scene space,
  role: 'unit' | 'unit-ghost' | 'container' | 'hole' | 'violation' | 'guide' | 'label',
  unitId: int | null,
  tag?: string                      // optional, kernel-opaque; see section 18.4
}
```
- Roles, not colours: the host themes them. The optional `tag` (section 18.4) lets a projector mark parity or branch cuts, and the host maps tags to a palette plus patterns.
- Every unit primitive carries `unitId`, so picking works in any projection. Units outside a slice are not pickable. Inspect works from the id, regardless of projection.
- Projectors are pure data-to-data, so they run headless and inside isolated runners.

---

## 5. Pipeline

### 5.1 Stage order [F]
`Seed` once per attempt, then per step `Propose`, `Adjust(step)`, `Validate`, then `Adjust(settle)`, a final `Validate`, and `Finalize` once.

### 5.2 Registration [F]
`registerStage(stage, handler, { id, order = 100, scope?, apiVersion, meta })`
- Handlers are ordered by `(order, id)`. Re-registering an `id` replaces it.
- `runPipeline` takes a registry snapshot at start. Hot reloads and toggles affect only the next run.
- `Adjust` has two scopes: `step` and `settle`.

### 5.3 Handler inputs (read-only) [F]
```text
StateView { dim, container, config, step, attemptIndex, count,
            unit(id) -> frozen copy of one unit,
            neighbors(unitOrProposed, margin) -> ids,       // kernel broadphase
            meta(id), geometry handle }
ctx       { rng, tolerance, limits, log(code, data) }
```

### 5.4 Stage contracts [F]

| Stage | Returns | Notes |
|---|---|---|
| Seed | `Patch` (fixed units) plus `seedExpression` | Once per attempt. Pre-placed or fixed units get `role: 'fixed'`. |
| Propose | `{ unit: ProposedUnit, anchor?: number[] }` or `null` (skip) | Optional `onReject(ctx, rejection) -> ProposedUnit or null`, capped at `limits.maxRetriesPerStep`. Replaces `applyInterstitialStepDown`. |
| Adjust | `Patch` | The first Adjust handler sees the candidate in the Overlay. Handlers may move the candidate and existing units. |
| Validate | `Verdict` | The kernel always runs unit-unit and unit-container validators via the geometry. Plugin validators add to them. |
| Finalize | Metrics plus frozen snapshot | The one place the full state is frozen. |

### 5.5 Patch [F]
```text
Patch { schemaVersion: 1, ops: Op[] }
Op = add { unit: ProposedUnit, anchor?: number[] | null }      // anchor and role placement [P]
   | update { id, set: { coords?, orientation?, params? } }
   | remove { id }
   | note { code, data }
   | metric { key, value }
```
- Atomic: one bad op rejects the whole patch. It is logged as `PATCH_REJECTED` and the run continues.
- `shape` is immutable. `fixed` units cannot be updated or removed. An unknown id or a duplicate `add` rejects the patch.
- Two plugins updating the same unit are applied in stage order, last writer wins, and a `CONFLICT` note is recorded.
- Ops per patch are capped relative to N (value in section 13).

### 5.6 Verdict, Progress, AttemptSpec [F]
```text
Verdict     { ok: boolean, violations: [{ code, unitIds, shortfall, severity: 'hard' | 'soft' }] }   // soft affects scoring only
Progress    { step, placed, skipped, rejectedStreak, lastOutcome, attemptIndex }
AttemptSpec { label, container: Container | null, countLimit: int | null, overrides }               // container null = unbounded
```

### 5.7 Transactions [F]
Each step uses a copy-on-write Overlay (state plus pending patches). If Validate passes, the step commits; otherwise it rolls back and `onReject` runs. After the retry cap the step is recorded as `skipped`. The step index `n` advances on a skip, because formula positions are fixed per `n`. Every committed patch emits an event for the event log.

### 5.8 Running [F]
`runPipeline(request) -> RunHandle { cancel(), progress, result: Promise<RunResult> }`. `RunResult` carries `blueprint`. The run yields to the UI between chunks. Cancel is cooperative at step boundaries.

### 5.9 Failure rules [F]
- A handler that throws rolls back its step. After 3 consecutive errors the plugin is disabled for the run. A strict mode (`onError: 'throw'`) is used by CI and fuzzing.
- A re-entrant `runPipeline` from a handler is refused with `NESTED_RUN`.
- In-page time budgets are advisory: the kernel flags `SLOW_HANDLER` after the fact. Hard preemption needs the isolated runner (section 10).
- Reads return frozen per-unit copies; a dev-mode proxy in tests flags mutation attempts.

---

## 6. Solver driver

### 6.1 SolverMode [F]
```text
SolverMode {
  id, apiVersion, name,
  controls: Control[],
  free: 'none' | 'units' | 'containerScale',
  parallelism: 'independent' | 'sequential',
  capabilities: string[],                              // for example needs ContainerKind.scale or .enclose
  begin(config, ctx) -> AttemptSpec,
  shouldContinue(progress, ctx) -> { continue: boolean, reason },
  adjustTarget(attemptResult, history, ctx) -> AttemptSpec | AttemptSpec[] | null,   // array = speculative batch; null = done
  selectWinner(attempts, ctx) -> { winnerId, ranking: [{ attemptId, key: number[] }] },
  describeResult(winner) -> { headline, free }
}
```

### 6.2 Modes [F]

| Mode | `shouldContinue` | `adjustTarget` | `selectWinner` |
|---|---|---|---|
| **Manual** (built in for v0.4.0) | `step < N` | Replays what today's sweep enumerates | Exactly today's leader rule |
| **Fill** (plugin) | Stop when `rejectedStreak >= patience` or `placed >= limits.maxUnits` | `null` after one attempt per spec | Most placed, then density, then lower `attemptIndex` |
| **Fit** (plugin) | Stop at `placed = N` or on failure | `enclose`: one unbounded pass, then `ContainerKind.enclose`. `bisect`: bracket by doubling, then bisect `ContainerKind.scale` | Smallest feasible measure |

### 6.3 Rules [F]
- A Fit attempt is feasible iff all N units were placed and the post-settle Validate passes.
- A container kind lacking `scale` (bisect) or `enclose` (enclose) cannot be used with Fit. The mode refuses at activation, not mid-run.
- Fill that never saturates stops at `limits.maxUnits` with `capped: true`; the winner is still valid.
- A Fit bracket that never finds a feasible size stops at `limits.maxScaleFactor` with `INFEASIBLE`.
- Fit assumes feasibility is monotone in size. After convergence the solver rechecks `s*` and `s*(1-eps)`. If the assumption is violated it falls back to a coarse scan and sets `monotone: 'violated'`.
- `N = 0` completes with an empty result and `density: null`.
- Winner keys compare lexicographically, with `attemptIndex` as the last tie-break. `selectWinner` always receives attempts sorted by `attemptIndex`, regardless of completion order. A `NaN` key ranks last and emits an event.
- Each attempt has its own state and rng, so concurrency cannot change the outcome.

---

## 7. Constraint energy

### 7.1 ConstraintTerm [F]
```text
ConstraintTerm {
  id, apiVersion, kind: 'hard' | 'soft', weight: number >= 0 = 1,
  dofs: 'positions' | 'positions+orientation',
  range?: number | null,                  // interaction range; null means all pairs (warns)
  unitEnergy?(u, ctx) -> number,
  pairEnergy?(a, b, ctx) -> number,
  globalEnergy?(view, ctx) -> number,
  unitGradient?(u, ctx) -> number[],
  pairGradient?(a, b, ctx) -> { a: number[], b: number[] },
  pairEnergyBatch?                         // required for isolated terms (section 10.5)
}
```
The kernel does the neighbour iteration. Terms never see the whole state unless they declare `globalEnergy`. A term that declares `globalEnergy` cannot be compiled to QUBO.

### 7.2 Energy mode [F]
- It runs as a built-in Adjust(settle) handler selected by `settle.mode: 'sequential' | 'energy'`. The default is `sequential`, which keeps the golden check. With no terms registered, energy mode is a no-op.
- Built-in terms: `overlap` and `boundary` are C1 penalties of the form `0.5 * k * max(0, tol - clearance)^2`, with gradients from the geometry. `anchor` is a spring toward `UnitMeta.anchor`. `fixed` units are excluded from the free degrees of freedom.
- The optimizer is kernel-owned and deterministic: a damped-dynamics relaxer first, L-BFGS reserved, with a penalty-weight continuation schedule. Plugins supply terms, never optimizers.
- Every registered gradient is finite-difference checked at registration (relative error under 1e-4). A failing term is rejected.
- Energy mode never replaces Validate. The final Validate is authoritative. An attempt that fails it is marked `unsettled` or `INFEASIBLE`, never silently accepted.
- Coincident units get a deterministic jitter from the seeded stream. A `NaN` energy or gradient disables that term for the run, with an event.

---

## 8. Blueprint, effective fit, event log

### 8.1 Blueprint [F]
```text
Blueprint {
  schemaVersion: 1, kind: 'fdip.blueprint',
  stamp: { engineVersion, kernelApi, createdAt, tool: 'host' | 'cli' | 'sandbox',
           build?: { badgeState, manifestHash, originKind, catalogId, commit } },       // not hashed; informational, never proof

  // ---- recipe keys ----
  space, geometry: { id, apiVersion, codeHash, params },
  container: Container,                                   // as requested
  config: { seed: int, tolerance, count: int | null,
            unitDefaults: { shape, params },
            solveMode: { id, apiVersion, codeHash, params },
            settle: { mode }, limits,
            executor?: { id, apiVersion, codeHash, precision, deterministic } },   // present when a non-inline executor ran attempts
  seedExpression: { formulaId, language: 'js-legacy' | 'fdip-expr@1',
                    form: 'polar2' | 'spherical3' | 'hyper' | 'cartesian' | 'custom',
                    terms: [{ name, source }], vars: { [name]: number } },
  constraintStack: [{ role: 'seed' | 'propose' | 'adjust' | 'validate' | 'term' | 'driver',
                      id, version, apiVersion, codeHash, order, scope | null, params }],

  // ---- result keys ----
  status: 'complete' | 'capped' | 'infeasible' | 'cancelled' | 'error',
  attempts: [{ index, label, spec: AttemptSpec, status, placed, skipped, metrics, unitsHash }],
  winner: { attemptIndex, key: number[], container: Container, free: object | null },
  finalUnits: Unit[],  unitMeta: UnitMeta[],
  skipped: [{ n, code }],
  effectiveFit: EffectiveFit,
  metrics: { core: { density, placed, requested, freeMeasure, ... }, plugins: { [pluginId]: json } },

  // ---- bookkeeping ----
  hashes: { engine, recipe, result, eventLog | null },
  eventLog: { embedded, count, level, complete },
  diagnostics: { timingMs, warnings[] },                  // not hashed
  ext: {}                                                 // annotations, notes, thumbnails: not hashed, preserved on round-trip
}
```
Rules:
- The recipe and result key groups stay flat at the top level; the three hashes separate them.
- `hashes.engine` covers the engine version, kernel API and the code hashes of the geometry, solver and every stack entry ("same code?"). `hashes.recipe` and `hashes.result` cover their key groups.
- `stamp`, `diagnostics` and `ext` are never hashed. An imported `stamp.build` is displayed as a claim, never as verification. Unknown top-level keys go to `ext`. Import then export gives byte-identical hashed keys.
- Stack entries hold resolved JSON params only, never UI state.
- Non-winning attempts keep metrics and `unitsHash` only. Their full units live in the event log (`attempts: 'winner' | 'all'` on export).
- `winner.container` and `winner.free` are the answer in Fit mode. The ledger reads `winner.free` and `describeResult`.
- `UnitMeta.moved` accumulates at run time in the Overlay, so per-stage displacement exists even at log level `minimal`.
- Skipped steps are listed in `skipped[]`. `n` is never renumbered, and ids are never renumbered (gaps allowed).
- A cancelled or errored run keeps the last committed state, is flagged non-final, and still gets its hash.
- This design absorbs ROADMAP item 3.17 (schema version and reproducibility stamp).

### 8.2 EffectiveFit [F]
```text
EffectiveFit {
  schemaVersion: 1, form, frame: { origin: number[], basis: number[][] | null },
  samples: [{ n, id, seed: number[], actual: number[], delta: number[],
              displacement: number, moved: { [stageId]: number } }],
  summary: { count, rms: number[], max: number[], meanDisplacement, maxDisplacement,
             fractionMoved, byStage: { [stageId]: { totalDisplacement, unitsAffected } } },
  fit: null            // reserved for parametric refit (roadmap 3.12); no v1 behaviour
}
```

| Form | Terms | Angular terms wrap to |
|---|---|---|
| `polar2` | r, theta | (-pi, pi] |
| `spherical3` | r, theta, phi | theta in [0, pi], phi in (-pi, pi] |
| `hyper` | r, a1 ... a(d-1) | per-angle convention |
| `cartesian` | c1 ... cd | none |
| `custom` | deltas only | none |

- `seed = toForm(anchor)`, `actual = toForm(coords)`. `delta` wraps angular terms.
- The unwrapped formula value (for example theta = 2400 rad) appears only in the UI, from `seedExpression`. Undefined angles (r = 0) are `null`.
- Samples exist only for units with a non-null `anchor`. Fillers are counted, not sampled.
- Coordinate forms are kernel-shipped; there is no registration API yet.

### 8.3 EventLog [F]
```text
EventLog { schemaVersion: 1, recipeHash, level: 'minimal' | 'standard' | 'verbose', complete: boolean, events: Event[] }
Event    { seq, attempt | null, step | null, type, data }
```

| Type | Data | Levels |
|---|---|---|
| `run.start` / `run.end` | status | all |
| `attempt.start` / `attempt.end` | spec / status, unitsHash, metrics | all |
| `seed.patch` | accepted patch | all |
| `step.commit` | n, final unit, anchor, accepted patches `[{stage, id, patch}]` | all |
| `step.skip` | n, code | all |
| `step.reject` | n, stage, code | standard and up |
| `settle.patch` | stage, id, patch, iter | all |
| `settle.iter` | iter, energy, maxGrad (sampled) | verbose |
| `checkpoint` | seq, unitsHash (every 500 commits) | all |
| `select.winner` | attemptIndex, key | all |
| `note` | code, data | all |

- **Fold invariant:** folding events up to `attempt.end` reproduces that attempt's `finalUnits` (hash-equal) at every level. A test enforces it.
- Size caps drop `verbose` first, then `standard`. If the cap still bites, `complete: false`, replay is disabled with a message, and the Blueprint stays valid.
- In energy mode only sampled iterations plus the exact final `settle.patch` are logged.

### 8.4 API [F]
- `FDIP.blueprint`: `get(runRef?)`, `export({ attempts, includeEvents, level })`, `import(text, { mode: 'view' })`, `verify(bp, { mode: 'fold' | 'recompute', epsilon = 1e-9 })`, `diff(a, b)`, `effectiveFit(bp)`, `fold(log, seq)`, `canonicalize(obj)`, `hash(obj)`.
- Hook `onRunComplete(fn, key)` receives the frozen Blueprint. `onSweepComplete` and the legacy getters are unchanged.
- `verify` returns `{ ok, mode, hashMatches, maxDelta, firstMismatch, warnings[] }`.
- `diff` returns `{ recipe: [{path, a, b}], metrics: [{key, a, b, delta}], units: { moved: [{index, dist}], onlyA, onlyB }, effectiveFit }`. Units match by `UnitMeta.index`, never by array position.

### 8.5 Trust rules [F]
- **Replay** and fold-verify execute no code. **Recompute** reruns the recipe with local plugins whose hashes match, and compares within epsilon.
- A hash mismatch alone never means "tampered", only "not byte-identical" (cross-engine drift).
- An imported `js-legacy` seed source is never auto-executed. Recompute needs confirmation. `fdip-expr@1` (roadmap 4.3) may auto-run later.
- `verify(recompute)` returns `ok: null` with `NONREPRODUCIBLE_SOURCE` when `config.executor.deterministic` is `false`. Fold-verify and revalidation still apply.
- A missing or different plugin gives `PLUGIN_MISSING` or `PLUGIN_HASH_MISMATCH` as a warning. Code is never fetched from a blueprint.
- Importing a blueprint is loading untrusted data: schema-validated, size-capped (default 50 MB), depth-limited, string-limited. Labels render as text only. A lossy export (display precision) is flagged `lossy: true` and claims no hashes.
- The stamp carries no user-agent or OS data by default.

---

## 9. Scale-out interfaces

These are specified now so back ends can plug in later without core changes. Only the serial `InlineExecutor`, the `PackBuffer` view and the QUBO compiler ship with the kernel.

### 9.1 BatchExecutor (K1.6) [F]
```text
BatchExecutor { id, apiVersion,
  capabilities { maxConcurrency, precision: 'f64' | 'f32' | 'mixed', cancel, streaming,
                 transport: 'inline' | 'worker' | 'process' | 'remote' | 'bridge' },
  run(job, ctx) -> BatchHandle }
BatchJob    { schemaVersion: 1, jobId, recipe (pure JSON), attempts: AttemptSpec[], baseSeed, level, want }
BatchHandle { cancel(), onProgress(fn), results: AsyncIterable<AttemptResult>, done: Promise<Summary> }
AttemptResult { index, status, finalUnits, unitMeta, skipped, metrics, unitsHash, events | null,
                executor: { id, version, precision, ms,
                            transport?, language?, hardware?, deterministic? } }
```
- Executors receive pure-JSON recipes, never live state or closures.
- Each attempt's rng derives from `(baseSeed, index)`, never from scheduling. The host re-sorts results by `index` before `selectWinner`.
- The host revalidates returned units in f64, recomputes metrics and `unitsHash`, and rejects a mismatch as `rejected_result`. An f32 result that fails by tolerance may get an optional repair settle, flagged `repaired`.
- A failed attempt never fails the batch.
- Remote executors need per-use consent. Layout data leaving the machine is user-initiated egress, which keeps the no-telemetry decision intact.
- The Web Worker pool (roadmap 5.1) is the first non-trivial executor.

### 9.2 PackBuffer (K1.7) [F]
```text
PackBuffer { schemaVersion: 1,
             header: { dim, count, capacity (multiple of 4), geometryId, layout: 'soa', planes },
             data: Float64Array }
planes (in order): ids, shapeIndex, active, coords[d], orientation[len], params[names], anchor[d] + hasAnchor, fixed
element(plane p, row i) = data[p * capacity + i]
```
- `pack(view, { planes })` is a snapshot copy, never an alias, and may be moved as a Transferable.
- `unpack(buf, { planes })` diffs against state and returns a normal `Patch` of `update` ops in ascending id order. Only the `coords`, `orientation` and `params` planes are writable.
- A changed `fixed` row, a changed padded row or a non-finite value rejects the whole patch.
- Unused params are `0`, never `NaN`. Padding rows have `active = 0` and kernels must honour the mask.
- Never hashed. Neighbour lists (CSR) are reserved for a later version.
- **Wire form [F]:** over the bridge (9.4) the buffer is sent as little-endian float64 plus its JSON header, whatever the host platform.

### 9.3 QUBO adapter (K2.5) [F]
```text
compileQUBO({ discretizer | candidates, termIds, cardinality: { mode: 'exact' | 'max', target } | null,
              penalty: { auto: true, factor } | { values }, limits }) -> QUBOProblem
QUBOProblem { schemaVersion: 1,
              variables: [{ index, candidateIndex, group | null }],
              linear: number[],
              quadratic: { rows: int[], cols: int[], values: number[] },     // upper-triangular COO, sorted
              offset, penalties, stats: { n, nnz, density, maxDegree },
              hashes: { candidates, problem } }
decodeQUBO(problem, bits, { repair }) -> { patch, feasible, conflicts[], repaired }
```
- A `Discretizer` supplies candidate placements. Variable `x_c = 1` means candidate `c` is selected.
- Unit energies become the diagonal, pair energies become off-diagonal entries, and hard terms plus the cardinality and one-per-group constraints become penalties. Candidates violating a hard container clearance are removed before compiling. Fixed neighbours fold into linear terms.
- Rejected at compile time: global terms (`NOT_QUADRATIC`), pair terms without a finite `range` (`MISSING_RANGE`), oversized problems (`TOO_LARGE`), non-finite coefficients (`NON_FINITE`).
- Decoding yields a normal `Patch` that passes the normal Validate stage, so a poor sample is rejected rather than trusted. Optional repair is deterministic.
- The continuous polish afterwards is an ordinary settle. The solver itself stays outside the core.
- Solver output returns as `QuboSamples` (section 9.4). The host recomputes every sample's energy in f64 before believing it.

### 9.4 Bridge protocol `fdip-bridge@1` (D2, K1.9 spec, Phase K6) [F]
Lets out-of-process back ends in any language (Python, Rust, C++, CUDA, Qiskit or OpenQASM wrappers) run plugin roles. In-browser accelerators (inline, Worker, WebGPU) stay in the `executor` tier (10.1) and do not use the bridge.

- **Broker.** A browser cannot spawn processes, so the launcher is the broker. Standalone `file://` builds have no bridge, because the servers reject foreign Origins.
- **Envelope.** The K4.1 `Envelope` (section 10.3) is reused unchanged.
- **Transports.** stdio (NDJSON), IPC (unix socket or named pipe, same framing) and loopback HTTP (`POST /v1/<method>` with NDJSON streaming responses).
- **Binary frames.** A control line `{"binary":{"id","bytes":N}}` followed by N raw bytes. `PackBuffer` is little-endian float64 plus its JSON header.
- **`hello`.**
```text
hello { protocol: 'fdip-bridge@1', role: 'S' | 'E' | 'Q', languages,
        engine: { name, version, precision, hardware? },
        supports: { geometries, stack, dimMax },
        limits: { maxFrame, maxConcurrency, maxQuboVars, coefficientBits },
        deterministic: boolean, codeHash }
```
A protocol-version mismatch is refused. `hello` may also carry `NodeCapabilities` (section 16.1).

| Role | Receives | Returns | Host validation |
|---|---|---|---|
| **S** (settle or provider batch) | `PackBuffer` plus terms and params | `PackBuffer` delta or `Patch` | `unpack` to an atomic Patch, fixed rows untouched, a displacement cap, then Validate in f64 |
| **E** (native executor) | `BatchJob` JSON | `AttemptResult` stream | Revalidate units in f64, recompute metrics and `unitsHash` (9.1 rules) |
| **Q** (QUBO or quantum) | `QUBOProblem` plus `{shots, timeLimitMs, seed?}` | `QuboSamples` | Recompute each sample's energy in f64, `decodeQUBO` with optional repair, then Validate |

```text
QuboSamples { schemaVersion: 1, problemHash,
              samples: [{ bits: string, energy: number, occurrences: int }],       // bits as "0101..."
              solver: { name, kind: 'exact' | 'simulated-annealing' | 'quantum-annealer' | 'gate-model',
                        backend, shots, seed | null },
              timing }
```
- **Precision.** Annealer coefficient precision affects how good a sample is, never whether it is correct, because the host recomputes energies in f64.
- **Role E equivalence.** A native executor declares `supports.stack` as ports of specific JS `codeHash`es. It must pass the conformance vectors before it is labelled `conformant`. An unsupported entry returns `UNSUPPORTED_STACK`, and the host may fall back to `InlineExecutor`. Roles S and Q are far cheaper to build and ship first.
- **Provenance.** `AttemptResult.executor` gains `transport`, `language`, `hardware?` and `deterministic`; the recipe records `config.executor`. A non-deterministic source blocks recompute-verify (8.5).
- **Trust.** Endpoints are native code outside any sandbox: the highest-privilege feature.
  - They live only in a user-edited local `bridge.json`, never from the hub. Each needs per-endpoint consent bound to a hash of its config entry, and nothing auto-starts.
  - Commands are argv arrays with no shell, with an allow-listed environment.
  - Loopback is the default. A remote endpoint needs an allowlist plus per-run consent ("your layout leaves this machine").
  - The browser-to-launcher hop uses a per-session bearer token.
  - Cloud or quantum API keys stay in the endpoint's environment, never in the browser or a Blueprint.
  - No OS sandbox is promised. Containers or `bwrap` are the user's choice.
  - `conformant` is a self-run label, never "Verified".
- **Failure handling.** A crash or hang means timeout, kill and an `error` attempt, with optional `fallback: 'inline'`. `NaN`, an oversized frame or a binary desync is rejected or closes the transport. Concurrency is bounded by `maxConcurrency`, and results are re-sorted by index.
- **Machine-readable form.** K1.8 exports JSON Schemas, and `tests/conformance/` holds golden vectors (default-geometry per-pair decisions, `PackBuffer` round trip, QUBO energy parity).

---

## 10. Plugin runtime and verification

### 10.1 Trust tiers [F]
The host assigns the tier from the bundled `MANIFEST` or the hub catalog hash, never from the plugin's own claim.

| Tier | Meaning | Runs |
|---|---|---|
| `official` | Maintained in the main repository | In-page |
| `verified` | Hub-listed, hash-pinned | Isolated |
| `unverified` | Manual install, always labelled | Isolated |
| `executor` | User-installed back end (WebGPU, WASM, server, annealer) | In-page or in the launcher, with an explicit warning; never one-click from the hub until it has its own review policy |

### 10.2 Runner topology [F]
Host page, then a relay `<iframe sandbox="allow-scripts">` (opaque origin), then a dedicated Worker from a blob URL. The relay carries a meta CSP that the Worker inherits:
```text
default-src 'none'; script-src 'sha256-<relay>'; worker-src blob:; connect-src 'none';
img-src 'none'; style-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'
```
- The browser blocks network, string-eval and imports. No scan is involved.
- A `MessageChannel` port is transferred at init. No other channel exists.
- The shim removes clock, timers, randomness, `navigator`, `screen`, storage and network globals.
- Same runner artifact and policy in production, CI and the sandbox, so a plugin has no "test mode" to detect.
- **Fail closed:** if the runner cannot be built, untrusted plugins do not load and never fall back to in-page execution.
- **Spike K4.1-S0 (before building):** prove, in Chromium, Firefox, `file://` single-file builds and the Steam Deck browser, that a blob Worker inside a sandboxed `srcdoc` iframe inherits the CSP, that `eval` and `fetch` are blocked, that port transfer and transferable buffers work, and that termination is immediate. Everything in this section that depends on browser behaviour is provisional until the spike passes.

### 10.3 Envelope and handshake [F]
```text
Envelope { v: 1, kind: 'hello' | 'init' | 'call' | 'result' | 'error' | 'event' | 'cancel' | 'bye',
           channel, id, seq, method, params, result, error }
```
- Every inbound message is re-validated as plain JSON after the browser's structured clone: depth, size, key denylist (`__proto__`, `constructor`), no prototypes.
- The host sends `init` (api version, instance id, code hash, granted capabilities, limits). The plugin answers `hello` with its manifest and all registrations. Registrations are accepted only inside `hello`; late registration is denied.
- The runner reports the hash of the bytes it executes. A mismatch kills it.
- Plugin `meta` gains `caps`, `reads` and `dim`.

### 10.4 Capabilities [F]
Deny by default. Requested in `meta.caps`, granted by tier policy and user consent.

| Grantable | Never grantable to isolated plugins |
|---|---|
| `reg.stage`, `reg.geometry`, `reg.solver`, `reg.term`, `reg.projector`, `reg.discretizer`, `ui.declare`, `state.read.units` (neighbourhood slices or a `PackBuffer`), `state.read.meta`, `config.read`, `log.write` (rate-limited), `storage.plugin` (host-held, 64 KB), `compute.packbuffer` | network, filesystem, DOM, clipboard, timers, clock, randomness, plugin-to-plugin channels, `reg.executor` |

### 10.5 Limits, lifecycle, hot path [F]
- Limits are in section 0.7. A timeout or flood terminates the runner. Three strikes disable the plugin for the session. Hot reload is terminate plus respawn, so nothing can leak.
- **Hot-path rule:** isolated geometry and term providers are called only through batch methods (`clearanceBatch`, `containerClearanceBatch`, `pairEnergyBatch`). Official in-page providers keep single-pair calls.
- Isolated plugins get neighbourhood slices (`meta.reads`) or a `PackBuffer`, not live state.

### 10.6 K4.0 Declarative UI [F]
- Isolated plugins send JSON UI trees. Node kinds: group, text, button, toggle, number, slider, select, table, chart data, progress, modal.
- Slots: `toolbar`, `sidebar`, `modal`, `completion-action` (with an explicit `group`, which also removes label-text matching).
- The host renders with `textContent` only, inside a host-owned frame showing the plugin name and tier badge. Plugins get style tokens only, no URLs, HTML or styles. Events return as `ui.event { nodeId, value }`.
- The recorded registrations and trees double as the hub's automatic "what it adds" preview.

### 10.7 K4.2 AST gate (CI only) [F]
- A vendored, hash-pinned parser used only in CI.
- Hard rejects: `eval`, `Function`, any `.constructor` or `__proto__` access, `import`, `import()`, `importScripts`, network and storage globals, top-level `window` / `self` / `globalThis` / `this`, `with`, and dynamic computed keys that are not provably numeric.
- Review flags (not auto-reject): long or base64-like string literals, `atob`, `String.fromCharCode` chains, opaque minification.
- Output is a hashed `StaticReport`. The runner's CSP already blocks string-eval at runtime, so the gate is defence in depth.

### 10.8 K4.3 Determinism and fingerprint probe [F]
Each compute plugin runs repeatedly on identical recipes while viewport, locale, timezone, user agent, device scale, CPU throttle, message-delivery jitter and wall-clock date are varied. It passes iff `hashes.result` and the outbound message transcript are byte-identical within one engine, and within epsilon across Chromium and Firefox. A shim-integrity check compares the Worker's reachable global names against a pinned allow-list.

### 10.9 K4.4 Fuzzing and VerificationReport [F]
- Seeded, reproducible corpora: `N` in 0, 1, 5000, 50000; extreme tolerances; dimensions 1, 2, 3, 8, 32; coincident units; degenerate containers; scales 1e-12 to 1e12; zero quaternions; mutated messages against the host validator (wrong types, oversize, deep nesting, `__proto__` keys); 200 or more fresh and long-lived runs to catch count-triggered bombs; adversarial `storage.plugin` contents; virtual time-warp of host timers.
- Merges K4.2 to K4.4 plus observed-versus-declared capabilities into a hashed `VerificationReport` that the hub pipeline (roadmap 4.8) attaches to each catalog entry.
- **Proposed shape [P]:**
```text
VerificationReport { schemaVersion: 1, pluginId, codeHash, runnerHash,
                     static: StaticReport, determinism, fuzz,
                     caps: { declared, observed }, registrations[], uiPreview[],
                     verdict: 'pass' | 'review' | 'fail', reasons[] }
```

### 10.10 Residual risks [F]
DNS prefetch and similar browser leaks are only partly covered by CSP. Side channels such as spin-loop timing are out of scope. Dormant input-keyed triggers can evade fuzzing. No review proves harmlessness. The design layers defences and relies on none alone. The only data an isolated plugin can ever exfiltrate is what the host chooses to send it.

### 10.11 Build provenance and trust labels (D1, K4.5) [F unless tagged]
Principle: software cannot stop a fork from lying, because the AGPL allows modification. The design makes the honest path automatic, lets users verify a build outside the app, and ties privileges to signed hashes. Remedies for misuse of the marks are legal, not technical.

**Marks and attribution**
- *PlayCED* and *FDIP Engine* are both reserved project marks, and the "Verified" family of badges is reserved to the official catalog. The code remains AGPL-3.0-or-later.
- Descriptive attribution is explicitly permitted: compliant forks use `[Fork Name] — based on FDIP Engine`; plugins use `for PlayCED` or `FDIP-compatible`.
- The legal wording belongs in `TRADEMARK.md` (ROADMAP L.3), drafted by the maintainer and ideally a lawyer. This document is not legal advice.

**Files**
```text
brand.json    [P] { schemaVersion: 1, reservedMarks: ['PlayCED', 'FDIP Engine'],
                    reservedBadgeWords: ['Verified', 'Verified by Security Team', 'Official', 'Security Team'],
                    allowedPhrases: ['based on FDIP Engine', 'for PlayCED', 'FDIP-compatible'],
                    displayTemplates, officialKeyIds }
branding.json [P] { schemaVersion: 1, name, sourceUrl }
                    // name must not contain a reserved mark after NFKC and confusable folding;
                    // an invalid file is ignored with a warning
MANIFEST.json     { schemaVersion: 1, product, engineVersion, kernelApi, pluginApi,
                    build: { source, commit, reproducible, bundler },
                    files: [{ path, sha256, size, role }],
                    plugins: [{ id, version, sha256 }],
                    catalog: { id, keyIds[] },
                    signature: { keyId, alg: 'ed25519', sig } }
                    // signed over canonical JSON minus `signature`; manifestHash = SHA-256 of that form;
                    // LICENSE is excluded; builds are reproducible (sorted files, LF endings,
                    // no timestamps in hashed content)
BuildIdentity     { schemaVersion: 1, origin: { kind: 'official-release' | 'official-dev' | 'custom' | 'unknown', source, commit },
                    manifestHash, catalog: { id, trust: 'official' | 'custom' | 'none' },
                    modified: boolean,
                    badgeState: 'verified-playced' | 'custom-build' | 'developer-build' | 'unverified-build' }
                    // computed by the host; never settable by a plugin or a blueprint
```

**Badge derivation**

| `badgeState` | Condition | Shown as |
|---|---|---|
| `verified-playced` | Manifest signed by an official key, every file hash matches, official catalog | `PlayCED — an FDIP Engine` plus "Verified build" |
| `custom-build` | Official manifest but a file differs, or a valid `branding.json` without an official signature | `[Fork Name] — based on FDIP Engine`, or `Custom build — based on FDIP Engine` when no name is set |
| `developer-build` | No manifest (git checkout) | `Developer build — based on FDIP Engine` |
| `unverified-build` | Manifest unsigned, signature missing or key unknown | `Unverified build — based on FDIP Engine` |

- **Precedence [P]:** verified first; then an official-key manifest with differences gives `custom-build`; then a valid `branding.json` gives `custom-build`; then no manifest gives `developer-build`; otherwise `unverified-build`.
- The reserved marks appear as a build's own name only in the verified state.

**Tier is not label**
- The tier (10.1) controls how a plugin runs; the label is a branding claim.
- A locally edited bundled plugin drops from `official` to `unverified` (isolation). A banner-marked developer override exists.
- A custom catalog the user chose to trust (adding one needs a confirmation dialog showing the key fingerprint) gives its plugins the `verified` tier mechanically but the label "Custom catalog".
- "Verified by Security Team" is reserved to the official catalog key.

**UI and listings**
- Build badges and plugin trust labels are drawn only by host chrome, from `BuildIdentity` and catalog data.
- Plugin-supplied strings are normalized (NFKC, case-fold) and matched against `brand.json`. A match outside the allowed phrases raises a `RESERVED_TERM` review flag in the AST gate (10.7), and the same rule applies to hub listings. The text is also fenced inside the plugin's frame.
- The About dialog (ROADMAP 1.6) shows the badge, the source link (L.4) and a `TRADEMARK.md` link.

**Verification and phasing**
- The host contains a pure-JS, verify-only Ed25519. `tools/verify_build.py` is a vendored pure-Python verifier so a user can check a download before running it. The in-app check is a UX guard that the code attests about itself, not a security boundary.
- Stage 1 (v0.4.5, with K2.1): compute `manifestHash`, show `developer-build` or `unverified-build`, fill `stamp.build`. Stage 2 (v0.6.0, with K4): signing, `verified-playced`, tier gating and a signed catalog.
- **Spike K-P0** picks the signature format (minisign, OpenSSH signatures or raw Ed25519) before stage 2.
- A bundle embeds each source in a marked region and re-hashes it at start. The manifest cannot hash itself, so its hash travels in the signature.
- Offline and Steam Deck use work because every check is local. The revocation list shows "last checked". There is no phone-home.

---

## 11. Legacy mapping

| Today (0.3.1) | New home |
|---|---|
| `(x, y, r)` unit | `Unit` with `coords: [x, y]`, `shape: 'disk'`, `params: { r }` |
| Container circle / square / hexagon / custom | `Container` kind `disk` or `polygon` |
| `getContainerOutline()` | Shim over `Container` |
| `stepSweep` | `runPipeline` plus the Manual driver |
| `evalCustomFormula`, seed placement | Propose plugin |
| `snapToTangent` | Built-in Adjust(step) calling `snapToContact` |
| `overlapsExisting`, `containsCircle` | Built-in Validate via `isSeparated` / `containerClearance` |
| `applyInterstitialStepDown` | Default proposer's `onReject` (circle-aware, but a plugin, not kernel) |
| `computeEnclosingRadius`, `findTopSeed` | `ContainerKind.enclose` for `disk`, and the default Seed handler |
| `computeSessionEfficiency` | Kernel density from `measure` and `freeMeasure` |
| `createAttemptSession`, `updateLeaderPromotion` | Driver `adjustTarget` and `selectWinner` |
| `tolerance_and_clumping` | Adjust(settle) plugin |
| Legacy getters on N-D runs | xy shadow with `legacy: true`; 2D-only plugins are blocked by `meta.dim` |

---

## 12. Codes named in the design sessions

`PATCH_REJECTED`, `CONFLICT`, `NESTED_RUN`, `SLOW_HANDLER`, `EMPTY_FREE_SPACE`, `MEASURE_OVERFLOW`, `INFEASIBLE`, `PLUGIN_MISSING`, `PLUGIN_HASH_MISMATCH`, `NOT_QUADRATIC`, `MISSING_RANGE`, `TOO_LARGE`, `NON_FINITE`, `RESERVED_TERM`, `UNSUPPORTED_STACK`, `NONREPRODUCIBLE_SOURCE`, `CROSSCHECK_MISMATCH`. Statuses and flags: `rejected_result`, `repaired`, `unsettled`, `capped`, `monotone: 'violated'`, `complete: false`, `lossy: true`, `legacy: true`.
Further codes will be added here as they are implemented.

---

## 13. Open parameters (choose at implementation, then record here)

| Parameter | Used by |
|---|---|
| `limits.maxUnits` default | Fill mode, memory guard |
| `limits.maxRetriesPerStep` default | `onReject` ladder |
| `limits.maxScaleFactor` | Fit bracketing |
| `limits.maxPairChecks` | Brute-force and kd-tree broadphase budget |
| Ops-per-patch cap relative to N | Patch validation |
| `limits.maxQuboVars` | QUBO compiler |
| Event-log size caps per level | EventLog |
| Exact batch-method signatures | Section 3.6 |
| Bridge limits: default `maxFrame`, timeouts, Role S displacement cap | Section 9.4 |
| Signature format (spike K-P0) and official key ids | Section 10.11 |
| `brand.json` and `branding.json` final field set | Section 10.11 |
| IR limits (nodes per macro, depth, instantiations, bytes, `iter` bound) and the cost budget | Section 14.4 |
| Algebra `dim` cap, `maxPoints` for sweeps, parity-probe definition | Section 14.8 |
| Lesson size limits; LAN classroom sync decision (loopback exception) | Sections 15.2 and 16.4 |
| Scheduler: checkpoint blob size cap, calibration job, default policy values | Section 16.1 |
| Streaming: JSON versus binary quantized frames, optional built-in TLS | Section 16.3 |
| Post and attachment size limits | Section 17.2 |
| Constants of the 0.3.1 formula engine (`PI`, `TAU`, `PHI`) | Section 14.3 |
| 0.3.1 facts to record | See `HANDOFF_PASSOFF.md`, "Record these 0.3.1 facts" |

---

---

## 14. Block IR `fdip.blocks` (K7.1-K7.8)

Blocks are a small pure language with no I/O ops. A trusted host-side compiler turns the IR into an ordinary plugin, so strangers can share IR instead of JavaScript. Approved 2026-12-03. Numeric limits are [P].

### 14.1 Schema [F]
```text
BlocksDoc { schemaVersion: 1, kind: 'fdip.blocks',
            portability: 'exact' | 'portable' | 'engine',      // derived: the lowest op tier used; validated
            geometry?:  { id, dim, shapes: { [name]: { params: string[] } },
                          roots: { [rootName]: macroId | 'unbounded' } },
            solver?:    { id, roots: { [rootName]: macroId } },
            projector?: { id, accepts, controls, roots: { [rootName]: macroId } },
            algebras?:  { [algebraId]: Algebra },
            macros: { [macroId]: Macro },
            meta: { names, layout, notes } }                   // never hashed

Macro { in: Type[], params: string[], out: Type[], nodes: Node[], ret: Ref[] }
Node  = [ op, ...Arg ]
Arg   = number | Ref | { p: paramName }
Ref   = "i<k>"  (macro input k)  |  "n<k>"  (earlier node k)
Type  = 'num' | 'bool' | 'vec<N>' | 'unit' | 'orient' | 'patch' | 'prim' | 'elem<algebraId>'
        // [P] reserved: an optional dimension annotation on 'num' (for example 'num:L1.T-1'); ignored by the v1 validator, enforced from K10.4
Algebra { id, dim: int (<= 16) [P], basis: string[dim], table: number[dim][dim][dim] }
        // e_i * e_j = sum over k of table[i][j][k] * e_k
```
- Nodes are SSA and reference earlier nodes by position, so renaming never changes a hash.
- **Macros are content-addressed.** A macro's id is the SHA-256 of its canonical body, and the body contains its callees' ids, so a cycle would need a hash fixed point: **recursion is unrepresentable.** While editing, macros are referenced by name. Sealing resolves names to hashes bottom-up and fails on a name cycle.
- Editing a macro makes a new hash. Callers keep the old version until the user upgrades them.
- `meta` (names, layout, notes) is never hashed.
- The IR is stored as plain JSON in the Blueprint (`geometry.params.irHash` in the recipe, the IR itself in `ext`). `PackBuffer` carries unit data to compiled kernels, not the IR.

### 14.2 Roots (frozen names) [F]
Roots are per-unit or per-pair kernels. The kernel does all the looping, so users never write unbounded loops.

| Root | Maps to | Signature |
|---|---|---|
| `containerClearance` | `Geometry.containerClearance` | unit, container to num (0 or more means inside) |
| `clearance` | `Geometry.clearance` | unit, unit to num (the kernel tests it against tolerance) |
| `snapToContact` | `Geometry.snapToContact` | candidate, neighbours to coords |
| `bounds` | `Geometry.bounds` | unit, margin to min and max vectors |
| `measure`, `logMeasure` | `Geometry.measure` | unit to num |
| `section`, `shadow` | `Geometry.section` / `shadow` | unit, plane or axes to primitives |
| `project` | `ViewProjector.project` | per-unit kernel to primitives |
| `adjust`, `shouldContinue` | Adjust stage, solver stop rule | read-only view to `Patch`, or to bool |
| `pairEnergy`, `unitEnergy` | `ConstraintTerm` | num |
| `metric` | optional distance for probes | vec, vec to num |

Editor labels from earlier drafts map as: contains to `containerClearance`, intersects to `clearance`, projectToBoundary to `snapToContact`, measureBounds to `bounds`, to2D to `project`.
- A `patch` value is write-only: blocks add ops (`emit.update` and so on) but cannot read them back.
- The compiler emits the **batch** forms (`clearanceBatch`, `pairEnergyBatch`) that isolated plugins require.
- `"unbounded"` for `bounds` makes the kernel use brute-force broadphase. This is honest for indefinite metrics, where the interaction region can be unbounded.

### 14.3 Determinism: op tiers [F]
| Tier | Ops | Guarantee |
|---|---|---|
| Exact | add, sub, mul, div, sqrt, neg, abs, min, max, floor, ceil, comparisons | IEEE-754 correctly rounded: bit-identical on every engine |
| Portable | sin, cos, tan, atan2, exp, log, pow | Kernel-shipped, built only from Exact ops with a fixed algorithm: identical bits on every engine |
| Native | the engine's own `Math.*` | `portability: 'engine'`; compared within epsilon |

- ECMAScript does not contract `a*b+c` into a fused multiply-add. A cross-engine test (K7.1 acceptance) verifies the Exact and Portable claims.
- No reassociation or algebraic rewriting. `x+0` can change `-0`, `x*0` is not 0 for NaN or Infinity, and `x-x` is not 0 for Infinity. Constant folding runs only on Exact ops.
- `algebra.mul` sums in fixed order (`i` outer, `j` inner). Fold and iteration order are canonical.
- **Constants:** `PI` = 3.141592653589793, `TAU` = 6.283185307179586 (exactly `2*PI`), `PHI` = 1.618033988749895, all emitted as literals, never computed at run time. They must match the formula-engine constants of 0.3.1 (to be verified in `fdip_host.py`, see `HANDOFF_PASSOFF.md`) and the `fdip-expr@1` constant table (ROADMAP 4.3).
- Control flow: no `while`. Only `iter(n, body)` with a literal bound, and `fold` over kernel-provided finite lists (neighbours, vertices). `if` exists only as `select(cond, a, b)`, so domain-guard blocks are required for `sqrt`, `div` and `log`.
- Output ports are checked for finiteness at run time. A failure is a plugin error, never silent data.

### 14.4 Static validation (before any execution) [F]
Schema and type check; `hash(body) == id`; macro depth and expansion caps; instantiation cap; cost model (every loop has a literal bound, total cost is the sum of calls times body cost, compared with a budget); numeric lint; op allowlist; finite literals only; strings only in `meta` and never evaluated.
Limits [P]: nodes per macro at most 512; macro depth at most 16; instantiations at most 256; IR at most 256 KB; `iter` bound at most 1024; cost budget value set after benchmarking.

### 14.5 Compiler and AD [F]
- **Compiler (K7.3):** host-side and deterministic (stable ordering, no timestamps). Macro calls become functions, not inline copies, so code size stays linear. Static params give one instantiation per `(macro hash, params hash)`. Vectors with literal length compile to scalar locals. The output uses only constructs the K4.2 gate accepts. `codeHash = sha256(compiler version, IR hash, specialization)`, and the compiler version is part of `hashes.engine`.
- **Forward-mode AD:** a source-to-source transform driven by the `deriv` column of the op table derives `clearanceGradient`, `containerGradient` and `pairGradient`. Non-differentiable ops (`abs`, `min`, `max`, `floor`) use declared subgradient rules and are flagged `piecewise`. The existing registration gradient check (relative error under 1e-4) validates the result.
- **Run location:** compiled output is an ordinary plugin. For IR from outside the project it runs in the isolated runner (tier `unverified`, or `verified` if hub-listed). Because IR has no I/O, recompute-verify of an IR-only recipe may run without the `js-legacy` confirmation.

### 14.6 Probes, projector, editor [F]
- **Probes (K7.5):** the kernel's registration probes (symmetry, finiteness, gradient check, bounds soundness, scale law) re-run while editing.
- **Auto-projector (K7.6):** from `section` and `shadow` roots, with a slider per hidden axis above 3D. Parity and branch-cut views use `Primitive.tag` (section 4.2).
- **Editor (K7.4):** the canvas is a view of the IR: plain SVG regenerated from it, one `<g>` per node, one `<path>` per edge, event delegation on the root. Layout is automatic (left to right by dependency depth), and positions are optional `meta`. Interaction is tap-first: tap a palette entry to add, tap an output port then an input port to wire, long-press for a menu, pinch to zoom via `viewBox`. "Make block" infers typed ports from a selected subgraph. Macros drill in with a breadcrumb; undo is IR snapshots; a read-only text view shows the IR. A per-macro node cap keeps SVG fast. It is an `official`-tier in-page plugin in `openPluginModal`, and a single op table drives palette, checker, compiler, AD and docs. Spike K7-S0 measures a 400 to 500 node graph on the Steam Deck browser.

### 14.7 Atlas `fdip.atlas@1` (K7.7) [F]
```text
AtlasIndex { schemaVersion: 1, kind: 'fdip.atlas', entries: AtlasEntry[] }
AtlasEntry { id, title, topic, difficulty: 1..3,
             blocks: BlocksDoc | { ref, sha256 },
             controls: [{ param, label, min, max, step, default }],
             analogy: { text, caveat, refs: [{ title, url, doi, note }] },
             golden: { reference: { kind: 'hand-written' | 'closed-form', id },
                       points: [paramBinding], tolerance } }
```
- Presets are data only. Planned topics: split-complex numbers (`j*j = +1`), Cayley-Dickson algebras (complex, quaternion non-commutative, octonion non-associative, sedenion with zero divisors), nested fibre bundles (the fibre metric depends on base coordinates), fractional (Hausdorff-style) dimension (`measure` scales like `r^D`), multifractal measures, and branch-cut parity.
- Real-world analogies are labelled as analogies with a caveat. Any numeric real-world claim needs a cited source (the roadmap 3.13 rule).
- **Golden check:** each entry at each golden point must equal its hand-written reference rule: byte-equal for `exact` and `portable`, within epsilon for `engine`.

### 14.8 Axiom sweep (K7.8) [F]
```text
SweepSpec { schemaVersion: 1,
            target: { kind: 'algebra' | 'metric' | 'param', ref },
            axes: [{ path, values?: number[], range?: { from, to, steps } }],
            mode: 'grid' | 'random' | 'oat', maxPoints, seed,
            probes: ('commutativity' | 'associativity' | 'triangle' | 'parity' | 'identity' | 'zero-divisors')[],
            probeSamples: int, lawTolerance: number }          // relative tolerance
AxiomReport { pointIndex, binding,
              laws: { [law]: { holds: boolean, worst: number, scale: number, violations: int, examples: tuple[] } },
              structure: { density, minDist, neighbourHist, symmetryEstimate: { order, confidence } | null },
              nonFinite: int }
```
- **Mapping:** `SolverMode 'axiom_sweep'` has `free: 'none'` and `parallelism: 'independent'`. Each sweep point is one `AttemptSpec` whose `overrides: { irParams: binding }` is recorded in the recipe, so sweeps ride `BatchExecutor` and stay reproducible. The report table lands in `metrics.plugins.axiom_sweep`. `selectWinner` ranks by a user-chosen key.
- **Probes:** operand tuples come from the seeded `ctx.rng` stream for `(seed, pointIndex)`. `lawTolerance` is relative to operand scale, so float noise is not reported as a broken law; `worst` is still reported raw. The triangle probe needs a `metric` root and is skipped without one. The parity probe [P] samples closed loops and reports the net orientation flip.
- **Honesty:** `symmetryEstimate` is a heuristic and the UI says "candidate". The report never claims "quasicrystal" as fact.
- `maxPoints` caps the grid (value set at implementation).

### 14.9 Edge cases and guards [F]
| Case | Guard |
|---|---|
| Hostile IR (cycles, size bombs, unknown ops, `NaN` literals, huge `iter`) | Rejected by the validator before any execution |
| Exponential expansion | Functions not inlining; expansion and instantiation caps |
| Indefinite metrics (`dx*dx - dy*dy`) | `sqrt` needs a domain guard or a safe variant; `bounds` may be `unbounded` |
| Contract violations | `clearance` is auto-symmetrized (`min` of both orders); bounds soundness probe |
| Transcendental drift | Op tiers (section 14.3) |
| Compiler drift | Compiler version in `hashes.engine`; golden compile test |

---

## 15. Lessons `fdip.lesson@1` (K7.9)

The classroom is a separate system from the community exchange (section 17): its own document kind, importer, trust root and UI.

### 15.1 Schema [F]
```text
Lesson { schemaVersion: 1, kind: 'fdip.lesson', id, title, language,
         authors: [{ name, keyId? }], license,
         requires: { engine, features: string[] },
         steps: Step[],
         assets: { [name]: { mime: 'image/png' | 'image/jpeg' | 'image/webp', bytes, dataBase64 } },   // no SVG
         signature?: { keyId, alg: 'ed25519', sig } }             // the teacher's own key; over canonical JSON minus signature
Step   { id, title, markdown: string,                              // restricted subset, see below
         setup: { blueprint?: Blueprint | { hash }, blocks?: BlocksDoc | { hash }, atlasEntry?: id,
                  projector: { id, controls: [{ id, value, locked: boolean, min?, max? }] } },
         task?: { prompt, checks: Check[], hints: string[], attempts?: int },
         milestone?: { label } }
Check  = { kind: 'verify', mode: 'fold' | 'recompute', epsilon? }
       | { kind: 'metric', key, op: '>=' | '<=' | '==', value, tolerance? }
       | { kind: 'recipe-match', fields: string[] }
       | { kind: 'invariant', law, holds: boolean }                // via the K7.8 probes on the submitted IR
GradeReport { lessonId, stepId, checks: [{ kind, pass, detail }], engine, blueprintHash }   // local only
```
Correction to an earlier brief: `Blueprint.verify` belongs to the Blueprint API (K2.1 and K2.4, section 8.4), not K2.2.

### 15.2 Rules [F]
- **Recording:** teacher mode captures the current Blueprint, blocks and projector control values into a Step. Export is canonical, so the same lesson gives the same bytes.
- **Grading order:** a submitted Blueprint is imported with `mode: 'view'`; `verify` with `fold` always runs (no code); `recompute` runs only for IR-only recipes and official hash-matched plugins, never `js-legacy`.
- **Metric checks** recompute the metric from the submitted `finalUnits` via the geometry's `measure` and `freeMeasure`, never from the submitted `metrics`.
- A check needing a missing plugin reports `PLUGIN_MISSING` and the step is ungradable, not failed.
- **Markdown subset:** headings, paragraphs, emphasis, lists, code. No raw HTML. URLs are plain text, not clickable. Images only from `assets`. Rendering builds DOM nodes with `textContent`.
- A locked slider is a UX constraint, not a security boundary.
- **Trust:** a lesson is data. A signature means "signed by key `<fingerprint>`", never "Verified". The app never fetches lessons from the network and never uploads anything from the classroom.
- Posts from the community exchange may attach a lesson, but import goes through the classroom importer with its own confirmation.
- **Limits [P]:** lesson at most 20 MB, at most 200 steps, at most 50 assets.
- **LAN sync (optional, later, decision pending):** serving lessons to a classroom over a local network means listening beyond loopback, an exception to the 127.0.0.1-only rule (see section 16.4). The default is file-based distribution (zip, USB, download).

---

## 16. Distributed scheduling and streaming (K8.1-K8.2)

### 16.1 Scheduler schemas (K8.1) [F]
```text
hello gains an optional field (additive, K1.9):
NodeCapabilities { cores, memoryMB, simd: string[],
                   gpu: { api: 'cuda' | 'wgpu' | 'metal' | 'other', tier: 0..3, memoryMB } | null,
                   precision: ('f64' | 'f32')[], roles: ('S' | 'E' | 'Q')[],
                   deterministic: boolean, power?: 'mains' | 'battery' }       // self-reported hints only
Measured { latencyMs, throughputScore, calibrationHash }    // measured by the coordinator with a calibration job; never self-reported

ScheduledJob { schemaVersion: 1, jobId, batch: BatchJob,
               class: 'interactive' | 'normal' | 'background', priority: 0..9,
               requires: { roles?, precisionMin?, dimMax?, deterministic?, gpu? },
               preemptible: boolean, crossCheck?: 0 | 1 | 2, resume?: CheckpointBlob }
CheckpointBlob { schemaVersion: 1, jobId, attemptIndex, epoch, seq, step, unitsHash,
                 units: PackBuffer (wire form) | Unit[], unitMeta, skipped }   // taken only at step boundaries
SchedulerPolicy { aging: { afterMs, boost }, maxConcurrentPerNode,
                  preemption: 'checkpoint' | 'none', routing: 'fastest' | 'balanced' | 'locality' }
Bridge methods: sched.offer, sched.preempt { attempt, graceMs }, sched.checkpoint { blob }, sched.resume, sched.done, sched.cancel, sched.ping
```

### 16.2 Rules [F]
1. **Results are independent of routing.** Each attempt's rng derives from `(baseSeed, index)` and handlers are stateless, so the same recipe gives the same attempt result on any deterministic executor of the same precision class. Cross-precision results are flagged, never silently mixed, and the winner is chosen from host-recomputed metrics.
2. **Resumable means stateless.** A step boundary's whole state is units, meta and the step counter, because per-handler rng streams derive from the step. A plugin that keeps state across calls declares `meta.stateful`, which forces `preemptible: false` for any job whose stack contains it.
3. **Resume correctness:** an interrupted-then-resumed run must end with the same `unitsHash` as an uninterrupted run (byte-equal within one engine). This is a conformance vector. The host verifies a blob's `unitsHash` before accepting it.
4. **Checkpoints** occur every 500 commits (the event-log cadence) and at any step boundary after a `sched.preempt`.
5. **At-least-once with fencing.** Execution is idempotent by `(recipeHash, attemptIndex)`. Every assignment carries an `epoch` that increments on reassignment, and results with a stale epoch are discarded.
6. **Node loss:** a timeout reassigns the attempt from its last checkpoint with `epoch + 1`.
7. **Capabilities are untrusted hints.** The coordinator calibrates with a deterministic micro-job. A node whose results fail host revalidation earns strikes and is dropped for the session.
8. **Cross-check:** `crossCheck: k` runs an attempt on k extra nodes. A `unitsHash` mismatch within one engine and precision class raises `CROSSCHECK_MISMATCH`. Host revalidation still decides.
9. **Priority:** classes plus aging prevent starvation. Only `background` jobs are preempted by `interactive` ones. Scheduling order never affects results.
10. **Endpoints** are only those in the user's `bridge.json`, with the K6 per-run consent. There is no network discovery.
11. **Quantum endpoints** serve role Q jobs only, are non-preemptible, and are `deterministic: false`.
12. **Persistence:** the queue and checkpoint blobs are stored locally, so a coordinator restart resumes. Blob size is capped.
13. **Privacy:** layouts leave the machine only to consented endpoints. No telemetry.

### 16.3 Streaming schemas (K8.2) [F, wire details P]
```text
StreamProfile { schemaVersion: 1, maxFrameBytes: 262144, targetFps: 1..60, maxBitrateKbps: int,
                coordQuant: 'f64' | 'q16' | 'q32', lod: 'full' | 'auto' }
StreamHello   { protocol: 'fdip-stream@1', token, scope: 'view' | 'control', profile, client: { width, height, dpr } }
StreamFrame   { schemaVersion: 1, seq, t, kind: 'key' | 'delta',
                scene?: Scene,                                        // key frames
                delta?: { upsert: Primitive[], remove: int[], bounds? },   // keyed by (unitId, role)
                q?: { min: number[], max: number[] },                 // quantization frame for q16 or q32
                stats: { bytes, droppedFrames, lod: boolean } }
StreamControl { seq, kind: 'set-control' | 'pause' | 'resume' | 'seek' | 'request-key', id?, value? }
```
- The projector runs on the server. The thin client only draws primitives, and `Scene` is the contract boundary.
- **Bandwidth is the real limit.** 256 KB at 60 fps is about 15.4 MB/s, roughly 123 Mbit/s. So `maxFrameBytes` is a ceiling, not a target. The server picks fps and detail from `maxBitrateKbps` (frame budget = bitrate / 8 / fps): delta frames, then quantized coordinates, then `lod: 'auto'`. Any reduced-detail frame sets `stats.lod: true` and the viewer shows it.
- **Delta keying:** delta frames cover unit primitives only. A streamed projector must emit at most one primitive per `(unitId, role)`, otherwise the server sends key frames only. Container, hole, guide and label primitives change rarely and travel in key frames.
- **Transport:** NDJSON over HTTP streaming (`fetch` plus `ReadableStream`), which Python's standard library can serve. Controls go by `POST`. WebSocket is optional later, because the standard library has no server for it.
- **Replay:** the same frames can be produced from an `EventLog` fold (section 8.3), so `seek` works on recorded runs.
- Frames are never hashed, and `t` is stream-local. A stream cannot affect a Blueprint.

### 16.4 Security rules for remote streaming [F]
- **Non-loopback listening is an exception to the 127.0.0.1-only rule.** It is off by default and enabled only by an explicit `--listen ADDR`. It requires a random token of at least 128 bits shown in the launcher, a `Host` header allowlist (against DNS rebinding), an `Origin` check, a connection cap, idle timeouts and rate limits, with an optional client IP allowlist.
- Tokens are scoped. `view` is the default; `control` is a separate token that may only set the projector's declared controls and pause or seek, never install plugins or run code.
- Anything beyond a trusted LAN should use an SSH tunnel or a TLS reverse proxy. Built-in TLS [P] works only if the user supplies a certificate (standard-library `ssl`).
- **The viewer treats every frame as untrusted data.** It enforces the byte cap before parsing, JSON depth, the primitive cap (20000), finite numbers, kind and role allowlists, text via `textContent` with a length cap, and no images, URLs or HTML. Unknown fields are ignored, tags map to the host palette, a non-monotonic `seq` triggers a rate-limited `request-key`.
- **Runtime requirement:** the kernel is JavaScript, so a streaming host needs a JS runtime: Node (already optional for the tests) or a headless Chromium. This is an optional dependency of server nodes only, and the core app stays zero-dependency. The launcher must detect it and report clearly. How the 0.3.1 headless sweep runs JavaScript is still to be confirmed (`HANDOFF_PASSOFF.md`).

---

## 17. Community exchange `fdip.post@1` (K9.1)

Separate from the classroom (section 15): different document kind, importer and trust root. The forum never grades and the classroom never uses the network.

### 17.1 Schemas [F]
```text
Post  { schemaVersion: 1, kind: 'fdip.post', id, title, author: { name, keyId? }, license (SPDX), tags: string[],
        body: markdown subset,
        attachments: [{ kind: 'blueprint' | 'blocks' | 'lesson' | 'atlas-entry' | 'bundle', name, sha256, bytes, data? }],
        signature?: { keyId, alg: 'ed25519', sig } }
Index { schemaVersion: 1, kind: 'fdip.index', publisher: { name, keyId },
        posts: [{ id, title, tags, sha256, bytes, path }], signature }
```

### 17.2 Rules [F]
- The exchange is read-mostly: signed static JSON indexes (Git-backed repositories or any static host) plus links to GitHub Discussions (ROADMAP 4.6). The app has no accounts and no uploads. A user posts through their browser, or opens a pull request with an exported bundle.
- **Import is `mode: 'view'`:** schema validation, size caps, and a hash check against the index. No JavaScript is auto-run.
- An IR attachment may be compiled and run only after an explicit "Run", using the local compiler. A `js-legacy` attachment is shown as text with its hash and runs only through the normal plugin install flow.
- **Labels:** `Community`, and "Signed by key `<fingerprint>`". Never "Verified".
- Subscribing to an index is a user action with a fingerprint confirmation, like adding a custom catalog (section 10.11). Fetching is user-initiated: no phone-home and no auto-update. Local copies work offline.
- Moderation is delegated to the hosting platform and to ROADMAP 4.6. Reporting uses ROADMAP 4.5.
- Attachments are de-duplicated by `sha256`.
- **Limits [P]:** post at most 5 MB, attachments at most 20 MB in total.

---

## 18. v1.0.0 compatibility guarantees and extension points

### 18.1 Document kinds
| `kind` | `schemaVersion` | Section |
|---|---|---|
| `fdip.blueprint` | 1 | 8 |
| `fdip.blocks` | 1 | 14 |
| `fdip.atlas` | 1 | 14.7 |
| `fdip.lesson` | 1 | 15 |
| `fdip.post`, `fdip.index` | 1 | 17 |
| `fdip.bundle` (K10.3) | reserved | ROADMAP K10.3 |
| MANIFEST, `bridge.json`, `brand.json`, `branding.json` | 1 | 10.11, 9.4 |

Every JSON document starts with `{ schemaVersion, kind }`, so any importer can route and reject by those two fields before reading anything else.

### 18.2 Guarantees from v1.0.0 [F]
- Every `schemaVersion: 1` document remains importable by all 1.x releases. Changes are additive only until 2.0.
- Deprecations need at least two minor releases of notice, listed in `CHANGELOG.md`. The legacy 0.3.1 plugin API shims are frozen and listed. A `migrate` plus a test vector accompanies any schema version bump.
- Blueprints exported by v0.4.x to v0.9.x are kept as golden fixtures, and 1.0 must import and `verify` them.

### 18.3 Extension points v0.4.0 must leave open [F]
| Point | Why |
|---|---|
| `Primitive.tag?` accepted by the Scene validator, unknown tags tolerated | Parity and branch-cut views (K7.6) |
| `AttemptSpec.overrides` free-form JSON, recorded in the recipe | Axiom sweeps (K7.8) |
| `hello.capabilities` open object | `NodeCapabilities` (K8.1) |
| Handlers stateless by contract; `meta.stateful` flag reserved | Checkpoint and resume (K8.1) |
| Event-log checkpoints at step boundaries carry `unitsHash` | `CheckpointBlob` (K8.1) |
| Scenes with at most one primitive per `(unitId, role)` possible | Delta streaming (K8.2) |
| Type grammar reserving a `num` dimension annotation | Units of measure (K10.4) |
| `{ schemaVersion, kind }` header on every document | Routing (18.1) |

### 18.4 `Primitive.tag` [F, approved 2026-12-03]
```text
Primitive.tag?: string       // optional, kernel-opaque
  grammar: /^[a-z][a-z0-9._:-]{0,31}$/
  conventional values: 'parity:+', 'parity:-', 'branch:<k>', 'cut', 'null'
  the host maps tags to a fixed colour-blind-safe palette AND a pattern (hatch, dash or marker);
  an unknown tag gets a palette slot from hash(tag); plugins cannot supply colours;
  at most 16 distinct tags per Scene, extras collapse to 'other'
```

## Integrated deltas

- **D1** (build and brand provenance) is section 10.11. **D2** (polyglot server and quantum bridge) is section 9.4. Both were approved on 2026-12-01. Sections 14 to 18 (block IR, atlas, axiom sweep, lessons, scheduling, streaming, community exchange, compatibility) and `Primitive.tag` were approved on 2026-12-03.

## Change log

| Date | Change |
|---|---|
| 2026-12-01 | Sessions 1-4 compiled. Amendments approved: `UnitMeta.anchor`, `Geometry.snapToContact`, frozen `Progress`/`AttemptSpec`/`Verdict`/`Patch`, `UnitMeta.moved`, `RunResult.blueprint`, batch methods, `ConstraintTerm.range`, `adjustTarget` array form, plugin `meta` fields |
| 2026-12-01 | D1 and D2 approved and integrated. Naming decision: *PlayCED* and *FDIP Engine* are both reserved marks; descriptive attribution (`[Fork Name] — based on FDIP Engine`, `for PlayCED`, `FDIP-compatible`) is permitted. Added `stamp.build`, `config.executor`, `QuboSamples`, bridge `hello` and roles, `BuildIdentity`, `MANIFEST`, codes `RESERVED_TERM`, `UNSUPPORTED_STACK`, `NONREPRODUCIBLE_SOURCE` |
| 2026-12-03 | `Primitive.tag` approved. Added sections 14 to 18: `fdip.blocks` IR with AD and editor, `fdip.atlas@1`, axiom-sweep, `fdip.lesson@1`, `NodeCapabilities`/`ScheduledJob`/`CheckpointBlob`, `fdip-stream@1`, `fdip.post@1`, v1.0.0 compatibility guarantees. Code `CROSSCHECK_MISMATCH` |
