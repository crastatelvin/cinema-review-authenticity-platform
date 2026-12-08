"""P4-09: SBOM generator produces valid SPDX-JSON with purls."""

import importlib.util
from pathlib import Path


def _load():
    path = Path(__file__).resolve().parents[2] / "scripts" / "generate_sbom.py"
    spec = importlib.util.spec_from_file_location("generate_sbom", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sbom_shape():
    sbom = _load().build_sbom()
    assert sbom["spdxVersion"] == "SPDX-2.3"
    assert sbom["SPDXID"] == "SPDXRef-DOCUMENT"
    assert len(sbom["packages"]) > 20
    for package in sbom["packages"]:
        assert package["name"] and package["versionInfo"]
        ref = package["externalRefs"][0]
        assert ref["referenceLocator"].startswith("pkg:pypi/")
        assert package["SPDXID"].startswith("SPDXRef-Package-")
