# Check a synthetic R4 pair from Java, Node.js and .NET

[Java](CheckPair.java) embeds the review module. [Node.js](check-pair.mjs) and [.NET](dotnet/Program.cs) invoke the local Python launcher with argument lists. All three require the repository root, a prebuilt Java core and local synthetic files. The release, mode and date are fixed for fixture replay. No network, credentials or form service are involved. Commands below assume the [development environment](../../docs/tutorials/developer-onboarding.md).

```sh
python3 scripts/core.py build
python3 -B validation/helsenorge/test_profile.py -v
node examples/helsenorge-clients/check-pair.mjs \
  examples/helsenorge/nn/questionnaire.json examples/helsenorge/nn/response.json
```

The [test](../../validation/helsenorge/test_profile.py) compiles Java and .NET in temporary directories, compares exact report bytes in all three languages and exercises mismatched inputs. Each example accepts two paths, the Questionnaire then the response. Output is a local `review` report with issue codes, hashes and counts. On refusal the examples return 1 with a fixed message. Use the [CLI](../../docs/tutorials/milestone9-helsenorge.md) directly for complete blocked reports. No client authorizes use or delivery.
