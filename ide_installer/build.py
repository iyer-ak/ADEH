"""Build a self-contained VSIX without npm or network access."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'dist'


def main():
    pkg = json.loads((HERE / 'package.json').read_text(encoding='utf8'))
    ns = 'http://schemas.microsoft.com/developer/vsx-schema/2011'
    ET.register_namespace('', ns)
    tag = lambda name: '{' + ns + '}' + name
    manifest = ET.Element(tag('PackageManifest'), {'Version': '2.0.0'})
    metadata = ET.SubElement(manifest, tag('Metadata'))
    ET.SubElement(metadata, tag('Identity'), {'Language': 'en-US', 'Id': pkg['name'],
        'Version': pkg['version'], 'Publisher': pkg['publisher']})
    ET.SubElement(metadata, tag('DisplayName')).text = pkg['displayName']
    ET.SubElement(metadata, tag('Description'), {'xml:space': 'preserve'}).text = pkg['description']
    props = ET.SubElement(metadata, tag('Properties'))
    for key, value in [('Engine', pkg['engines']['vscode']), ('ExtensionKind', 'ui')]:
        ET.SubElement(props, tag('Property'), {'Id': 'Microsoft.VisualStudio.Code.' + key, 'Value': value})
    targets = ET.SubElement(manifest, tag('Installation'))
    ET.SubElement(targets, tag('InstallationTarget'), {'Id': 'Microsoft.VisualStudio.Code'})
    ET.SubElement(manifest, tag('Dependencies'))
    assets = ET.SubElement(manifest, tag('Assets'))
    for kind, path in [('Microsoft.VisualStudio.Code.Manifest', 'extension/package.json'),
                       ('Microsoft.VisualStudio.Services.Content.Details', 'extension/README.md')]:
        ET.SubElement(assets, tag('Asset'), {'Type': kind, 'Path': path, 'Addressable': 'true'})
    types = '''<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="json" ContentType="application/json"/>
<Default Extension="js" ContentType="application/javascript"/>
<Default Extension="cjs" ContentType="application/javascript"/>
<Default Extension="py" ContentType="text/plain"/>
<Default Extension="md" ContentType="text/markdown"/>
<Default Extension="vsixmanifest" ContentType="text/xml"/>
</Types>'''
    files = {f'extension/{n}': HERE / n for n in ('package.json', 'extension.js', 'README.md')}
    files['extension/payload/bootstrap.py'] = HERE / 'bootstrap.py'
    files['extension/payload/ADEH/delegate.py'] = ROOT / 'ADEH/delegate.py'
    for p in (ROOT / 'ADEH/local_delegate').iterdir():
        if p.is_file() and (p.suffix in ('.py', '.cjs') or p.name == 'rule.md'):
            files['extension/payload/ADEH/local_delegate/' + p.name] = p
    for name in ('patch.py', 'cline_ui.py', 'move_to_features.py', 'install_adeh.py',
                 'vscode_bridge.py', 'supervision.cjs'):
        files['extension/payload/vscode_handoff/' + name] = ROOT / 'vscode_handoff' / name
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{pkg['name']}-{pkg['version']}.vsix"
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        entries = {'[Content_Types].xml': types.encode(),
                   'extension.vsixmanifest': ET.tostring(manifest, encoding='utf-8', xml_declaration=True)}
        entries.update({name: path.read_bytes() for name, path in files.items()})
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() or 'extension/package.json' not in archive.namelist():
            raise ValueError('VSIX validation failed')
    print(target)


if __name__ == '__main__':
    main()
