# Milestone 10 · Java core performance

The [benchmark](../../validation/readiness/performance/Benchmark.java) exercises the generic Java API with fixed synthetic examples. The [sample](../../validation/readiness/performance/evidence.json) records timings, allocations, case sizes and SHA-256 digests. Performance sign-off remains open. These measurements cover one caller in a warm JVM. They cannot establish a service capacity, clinical safety or a production latency objective.

## Local sample on 2026-12-18

All 4,200 measured calls matched the expected bytes across three JVMs. With two groups, **the median was 18.60 ms including plan setup and 0.28 ms reusing the same plan and context**. Reuse here is limited to an identical synthetic request context. A different context requires a fresh validated binding.

| Operation | Input bytes | Output bytes | p50 ms | p95 ms | Calls/s | Mean KiB allocated/call |
|---|---:|---:|---:|---:|---:|---:|
| Inspect Web Template | 3,341 | 1,628 | 8.20 | 36.98 | 80.7 | 2,398 |
| Web Template → R4 | 3,341 | 22,074 | 15.25 | 57.45 | 44.3 | 3,845 |
| R4 → draft OPT | 1,404 | 34,456 | 17.12 | 61.03 | 38.0 | 3,785 |
| 2 groups, new plan | 1,560 | 6,697 | 18.60 | 65.07 | 33.8 | 4,360 |
| 2 groups, reused plan | 1,560 | 6,697 | 0.28 | 5.80 | 838.1 | 256 |
| 16 groups, reused plan | 4,468 | 30,140 | 0.99 | 15.71 | 254.6 | 1,228 |
| 64 groups, reused plan | 17,164 | 110,758 | 10.25 | 39.88 | 64.4 | 4,766 |

Increasing from 16 to 64 groups raised mean allocation 3.9-fold and median latency 10.3-fold. The three sizes do not establish a scaling law. Each JVM recorded 59 collections during measurement. Forward medians varied from 11.10 to 21.87 ms between JVMs. The slowest new-plan call took 1.19 seconds.

The shared Linux amd64 host exposed four processors to OpenJDK 21.0.13, with a cgroup quota of four CPU equivalents and a 16 GiB memory limit. Other Java, Python and Chromium work ran concurrently. The shared cgroup reported throttling in 1,344 of 1,349 quota periods over the launcher run, including compilation. The counters cover all processes in that group. The JVM used serial GC and `-Xms256m -Xmx256m`. Python 3.12.14 launched each JVM separately using the [locked dependencies](../../core/dependencies.sha256), including Jackson core and databind 2.22.4. Both timing and the amount of work performed by the JVM can vary with scheduling, compilation and collection.

## Scope and controls

- **Inspect and forward.** [Web Template 2.3](../../examples/conversion/measurements.json) has seven clinical nodes. `Conversions.inspect` imports the template and validates the canonical model. `Conversions.convert` in extended mode also creates a base R4 4.0.1 Questionnaire and report. Only six nodes project. The [expected envelope](../../examples/conversion/generated-measurements.json) still reports the omitted mandatory coded question.
- **Reverse.** `ReverseConversions.convert` in extended mode imports the [independent R4 form](../../examples/reverse/inputs/medication-intake.json) and emits a [draft OPT XML v1 envelope](../../examples/reverse/generated-intake.json). All six items project to proposed storage. Semantics remain unassessed in both definition conversions.
- **Response.** `ClinicalData.convert` maps a synthetic R4 QuestionnaireResponse to canonical Composition JSON. The [measurements agreement](../../examples/data/measurements/) supplies explicit mapping, Questionnaire, model and execution context bytes. The new-plan case constructs `ClinicalData` on every call, including model replay. The other cases reuse one validated instance with exactly the same agreement and context within that JVM. The displayed input size counts the response alone. The original two groups have six answers, one missing optional item and repeated notes. The larger inputs repeat this ordered pair eight and 32 times in compact JSON, preserving decimal scale.
- **Boundary.** The 64-group response fills the [256-entry trace](../../core/src/main/java/org/openehr/bridge/AnswerLedger.java) with 64 groups and 192 answers. An untimed 66-group control must return `INSTANCE_LIMIT`. This boundary depends on the answer structure. The harness also checks counts, trace equality and compact response bytes after converting the actual generated Composition back with the same explicit context.

The benchmark fixes the conversion date at `2026-12-18`. It compares forward and reverse bytes against the checked-in envelopes. For the two-group response it compares the Java result against the stored CLI result after removing the CLI-only wire report and ignoring key order. Every warm-up and measured operation must then reproduce exact compact Java output bytes. The [runner](../../validation/readiness/performance/run.py) compares input and output sizes and digests across JVMs and against the recorded sample. No response body or input path appears in the JSON report.

## Measurement method

Each of three sequential JVMs runs 100 warm-up rounds and 200 measured rounds. A single thread runs each case once per round and rotates the starting case. `System.nanoTime()` surrounds the API call and compact serialization of the entire result, including reports. Policy reads, model validation and instance readback stay inside their normal API calls. Source fixture loading, synthetic generation, preflight, compilation, JVM startup, output comparison and statistical calculations are outside the timed window.

Percentiles use nearest rank across 600 calls per case. Calls per second divide those calls by the sum of their own elapsed times. This estimates serial throughput for the measured operation only. Mean allocation uses the current thread's allocated-byte counter. It excludes other threads and does not measure retained heap, peak resident memory or the container memory needed for multiple requests. GC counts span all measured rounds in each JVM.

## Reproduce

Use Python 3.12 and a HotSpot JDK 21 with thread allocation counters. Run from the repository root. For first-time dependency acquisition use `python3 scripts/core.py --fetch build`. With the pinned JARs in `.cache/m2` or `BRIDGE_M2`, the following commands work offline.

```sh
set -eu
python3 scripts/core.py build
python3 validation/readiness/performance/test_run.py -v
python3 validation/readiness/performance/run.py --smoke
work=$(mktemp -d)
python3 validation/readiness/performance/run.py > "$work/performance.json"
```

Build the core from the same checkout before measuring. The runner verifies the classpath, compiles only the harness in a temporary directory and allows 180 seconds per benchmark JVM. The smoke check uses one JVM, two warm-up rounds and five measured rounds. CI checks correctness, sample counts, positive timing and allocation data, the dependency lock and byte fingerprints. It never compares elapsed times with the reference. The runner writes a candidate report to standard output and exits with an error if its stable fields differ. Inspect deliberate dependency or output changes before replacing the sample. Always redirect to a separate file.

## Open performance gates

Agree workload mixes, concurrency, process limits, latency and throughput objectives with operators. Repeat on an isolated target with real scheduling and memory constraints, recording cold starts, queue time, timeouts, cancellation, peak resident memory and sustained GC pressure. Include larger and rejected definitions, parallel requests, Java worker startup, optional readers, browser interaction, external validation and any separately authorized integration. This test exercises none of those deployment paths. Keep exact model, policy and context checks in place when assessing optimization.
