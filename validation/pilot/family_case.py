"""Offline Java transfers for the two reviewed synthetic family histories."""
from dataclasses import dataclass, field
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Callable

AUTHORING = Path(__file__).resolve().parents[1] / "authoring"
sys.path.insert(0, str(AUTHORING))
import family_fixtures
import review_family
import verify_absence as absence
import verify_independent_records as independent
from validate import decode, read
from verify import ROOT, compact, digest, launcher, require
from verify_scoped import canonical, checked

# This review pins both independently written inputs, the first review and its staged files.
REVIEW = "adc142185b83bd08bc67736388b70072b7308d7f1d83549039d3e72c32e0c8db"
NOTICE = "a420b34f7c46b969771263ea2a8973b14038f0752816a183f862b0ccbc477ca0"
FORMATS = ("sdc", "opt")


def pinned(path, expected):
    raw = read(path)
    require(digest(raw) == expected)
    return raw


def save(folder, name, raw):
    path = folder / name
    path.write_bytes(raw)
    return path


@dataclass(frozen=True, repr=False)
class FamilyCase:
    name: str
    date: str
    _work: Path
    _run: Callable
    _pairs: dict
    _model: dict
    _sample: dict
    _execution: bytes
    _data: dict
    _contexts: dict
    _pins: dict
    _receipts: dict = field(default_factory=dict)

    @property
    def questionnaire(self):
        return self._pairs["sdc"][0]

    @property
    def opt(self):
        return self._pairs["opt"][0]

    @property
    def response(self):
        return self._data["sdc"]

    @property
    def composition(self):
        return self._data["opt"]

    def to_composition(self, response: bytes) -> bytes:
        return self._transfer("sdc", "opt", response)

    def to_response(self, composition: bytes) -> bytes:
        return self._transfer("opt", "sdc", composition)

    def _transfer(self, source, target, data):
        # Require the caller to account for every server-side difference before crossing this boundary.
        self._receipts.pop(source, None)
        require(data == self._data[source])
        definition, manifest = self._pairs[source]
        context = self._contexts[source]
        layout = ["clinical-order"] if target == "sdc" else []
        with TemporaryDirectory(dir=self._work) as tmp:
            folder = Path(tmp)
            args = (save(folder, "definition", definition), save(folder, "manifest", manifest), digest(manifest),
                    save(folder, "data", data), save(folder, "context", context), digest(context),
                    save(folder, "execution", self._execution), digest(self._execution))
            raw = self._run("absence", "record-transfer", source, "extended", self.date, *args, *layout)
            result = checked(raw)
            report = result["report"]
            require(report["policy"] == independent.POLICY and report["recordValidation"] == "independent-check-required"
                    and report["operationOutcome"] == decode(pinned(ROOT / "contracts/conversion-warning.json", NOTICE)))
            require([report[k] for k in ("sourceSha256", "manifestSha256", "sourceDataSha256",
                                         "contextSha256", "executionSha256")] ==
                    [digest(v) for v in (definition, manifest, data, context, self._execution)])
            # Compare the entire ordered 0.3.0 sample, model and all four target files to the other side.
            verified = independent.successful(result, target, self._pairs[target], self._data[target],
                                              self._contexts[target], self._model, self._sample)
            require(digest(raw) == self._pins[source] == verified["receiptSha256"])
            exported = self._run("absence", "extract-record-transfer", *args, save(folder, "receipt", raw), "data")
            require(exported == self._data[target])
            self._receipts[source] = digest(raw)
            return exported

    def evidence(self):
        require(self._receipts == self._pins)
        return {"policy": independent.POLICY, "date": self.date, "schemaVersion": self._model["schemaVersion"],
                "clinicalApproval": False, "standaloneEquivalent": False, "attributionVerified": False,
                "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
                "definitionSha256": digest(canonical(self._model)), "sampleSha256": digest(canonical(self._sample)),
                "occurrences": len(self._sample["occurrences"]), "executionSha256": digest(self._execution),
                "sameOrderedSample": True, "warningSha256": NOTICE,
                "transfers": {fmt: {"sourceSha256": digest(self._pairs[fmt][0]),
                                    "manifestSha256": digest(self._pairs[fmt][1]),
                                    "contextSha256": digest(self._contexts[fmt]),
                                    "dataSha256": digest(self._data[fmt]),
                                    "receiptSha256": self._receipts[fmt]} for fmt in FORMATS}}


def build(work: Path) -> tuple[FamilyCase, FamilyCase]:
    """Regenerate only the pinned drafts. The second pair was authored without either Java writer."""
    work = work.resolve()
    work.mkdir(mode=0o700, exist_ok=True)
    other = decode(pinned(independent.EVIDENCE, REVIEW))
    first = decode(pinned(AUTHORING / "composition-evidence.json", other["baselineSha256"]))
    prior = decode(pinned(AUTHORING / "absence-evidence.json", first["absenceEvidenceSha256"]))
    pinned(ROOT / "contracts/conversion-warning.json", NOTICE)
    model_bytes = pinned(absence.MODEL, first["sourceSha256"])
    sample_bytes = pinned(absence.SAMPLE, first["sampleSha256"])
    model, sample = decode(model_bytes), decode(sample_bytes)
    execution = pinned(absence.EXAMPLES / "absence-execution/family-history.json", first["executionSha256"])
    require(canonical(sample) == canonical(family_fixtures.declaration("ab", sample)))
    run = launcher()
    day = first["date"]
    staged, contexts = {}, {}
    with TemporaryDirectory(dir=work) as tmp:
        folder = Path(tmp)
        definition_source = save(folder, "model", model_bytes)
        sample_source = save(folder, "sample", sample_bytes)
        for fmt in FORMATS:
            layout = ["clinical-order"] if fmt == "sdc" else []
            result = checked(run("absence", "project", fmt, "extended", day, definition_source, *layout))
            name = absence.FILES[fmt][0]
            definition = staged[name] = absence.native_bytes(fmt, result)
            manifest = compact(result["manifest"])
            require(digest(definition) == other["stagedSha256"][name]
                    and digest(manifest) == other["manifestSha256"][fmt])
            args = (save(folder, name, definition), save(folder, fmt + "-manifest", manifest),
                    digest(manifest), sample_source)
            if fmt == "sdc":
                encoded = checked(run("absence", "encode", fmt, day, *args))
                record, ctx, pin = "response.json", "sdc", prior["formats"][fmt]["contextSha256"]
            else:
                encoded = checked(run("absence", "record-encode", day, *args,
                                      save(folder, "execution", execution), digest(execution)))
                record, ctx, pin = "composition.json", "composition", first["contextSha256"]
            data = staged[record] = compact(encoded["native"])
            context = contexts[fmt] = pinned(absence.EXAMPLES / f"absence-contexts/{ctx}.json", pin)
            require(digest(data) == other["stagedSha256"][record] and context == compact(encoded["context"])
                    and context == compact(absence.expected_context(fmt, manifest, data, sample)))
    pairs = review_family.mappings(staged)
    original = FamilyCase("family-history", day, work, run, pairs, model, sample, execution,
                          {"sdc": staged["response.json"], "opt": staged["composition.json"]}, contexts,
                          {fmt: first["transfers"][fmt]["transferSha256"] for fmt in FORMATS})

    sample, execution = independent.interview(model)
    require(digest(canonical(sample)) == other["sampleSha256"] and digest(execution) == other["executionSha256"])
    records = {"sdc": compact(independent.response()), "opt": compact(independent.composition())}
    contexts = {}
    for fmt, data in records.items():
        pins = other["transfers"][fmt]
        context = contexts[fmt] = compact(absence.expected_context(fmt, pairs[fmt][1], data, sample))
        require(digest(data) == pins["dataSha256"]["exact"] and digest(context) == pins["contextSha256"])
    authored = FamilyCase("family-independent", other["date"], work, run, pairs, model, sample, execution,
                          records, contexts, {fmt: other["transfers"][fmt]["receiptSha256"] for fmt in FORMATS})
    return original, authored
