#!/usr/bin/env python3
"""Generate an SPDX-JSON SBOM from the running environment (P4-09).

Uses importlib.metadata so it works in the backend venv/CI without extra
tooling. Output: one package per installed distribution with a purl.

Usage: python scripts/generate_sbom.py [--out sbom.spdx.json]
"""

from __future__ import annotations

import argparse
import json
from importlib import metadata
from pathlib import Path


def build_sbom(name: str = "cineverity-backend") -> dict:
    packages = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
        pkg_name = dist.metadata["Name"]
        version = dist.version
        if not pkg_name:
            continue
        packages.append(
            {
                "name": pkg_name,
                "SPDXID": f"SPDXRef-Package-{pkg_name.replace('-', '').replace('_', '').replace('.', '')}",
                "versionInfo": version,
                "downloadLocation": "NOASSERTION",
                "externalRefs": [
                    {"referenceCategory": "PACKAGE-MANAGER", "referenceType": "purl",
                     "referenceLocator": f"pkg:pypi/{pkg_name.lower()}@{version}"}
                ],
            }
        )
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": name,
        "documentNamespace": f"https://cineverity.invalid/sbom/{name}",
        "creationInfo": {"creators": ["Tool: scripts/generate_sbom.py"]},
        "packages": packages,
        "hasExtractedLicensingInfos": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="sbom.spdx.json")
    args = parser.parse_args()
    sbom = build_sbom()
    Path(args.out).write_text(json.dumps(sbom, indent=2))
    print(f"wrote {args.out}: {len(sbom['packages'])} packages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
