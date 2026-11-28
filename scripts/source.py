import json
import plistlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

ipa, previous, repository, upstream, tag, expected_build = sys.argv[1:]
ipa = Path(ipa)
source = json.loads(Path(previous).read_text())
app, = source["apps"]
with ZipFile(ipa) as archive:
    if archive.testzip():
        raise ValueError("Damaged IPA")
    root = "Payload/Minis.app/"
    info = plistlib.loads(archive.read(root + "Info.plist"))
    if info["CFBundleIdentifier"] != app["bundleIdentifier"] or info["CFBundleVersion"] != expected_build:
        raise ValueError("Unexpected IPA identity or build number")
    bundles = [root, *(root + f"PlugIns/{name}.appex/" for name in
                       ("MinisShare", "AgentWidgetExtension", "MinisFileProvider"))]
    privacy = {}
    for bundle in bundles:
        metadata = plistlib.loads(archive.read(bundle + "Info.plist"))
        if metadata["CFBundleVersion"] != expected_build:
            raise ValueError("Extension build number differs from main app")
        privacy.update({k: v for k, v in metadata.items() if "UsageDescription" in k and isinstance(v, str)})
    archive.getinfo(root + "alpine-rootfs.zip")

icon = f"https://raw.githubusercontent.com/OpenMinis/OpenMinis/{upstream}/src/ios/Assets.xcassets/AppIcon.appiconset/Icon-1024.png"
source["iconURL"] = app["iconURL"] = icon
app["appPermissions"] = {
    "privacy": privacy,
    "entitlements": json.loads(ipa.with_name("entitlements.json").read_text()),
}
app["versions"].insert(0, {
    "version": info["CFBundleShortVersionString"],
    "buildVersion": expected_build,
    "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "size": ipa.stat().st_size,
    "downloadURL": f"https://github.com/{repository}/releases/download/{tag}/{ipa.name}",
    "minOSVersion": info["MinimumOSVersion"],
})
ipa.with_name("source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2) + "\n")
