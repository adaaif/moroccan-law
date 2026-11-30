"""An update of the phone app «الإرث المغربي» as the Expo Updates protocol (v1) describes it, built and signed. Pure, with
no Django: the publisher runs it on its own machine (the app's publish-ota.sh), and the server only reads what it
wrote (services/app_updates.py).

An update is a folder, `<runtime>/<platform>/<update id>/` under APP_UPDATES_ROOT:

    update.json         written by publish-ota.sh: {id, createdAt, runtimeVersion, platform, gitCommit, expoClient}, or,
                        for a rollback, {id, createdAt, runtimeVersion, platform, directive: "rollBackToEmbedded"}
    metadata.json       `expo export`'s list of the bundle and the assets
    _expo/static/js/<platform>/*.hbc, assets/*      the files, which nginx serves at /app/updates/ (deploy/nginx.conf)
    signed-manifest.json and .sig, or signed-directive.json and .sig      the answer and its signature, written here

The manifest is a pure function of the folder: its files, their hashes, update.json and the address nginx serves the
files at. So the publisher writes the exact bytes the server will send and signs them with the code-signing key, which
never leaves the publisher's machine (~/keystores/irth-ota/private-key.pem). A phone built with the certificate
(the app's certs/certificate.pem, named in its app.json) refuses anything that key did not sign: whoever could write in
the server's folder still could not send code to a phone.

The signature is RSASSA-PKCS1-v1_5 over SHA-256 of the part's body, in standard base64, sent as the part's header
`expo-signature: sig="…", keyid="main", alg="rsa-v1_5-sha256"`, as expo-updates' code signing reads it.

    python -m apps.seo.services.app_manifest sign <update folder> --root <staging root> --base-url <url> --key <pem>
"""
import argparse
import hashlib
import json
import mimetypes
import re
import sys
import uuid
from base64 import b64encode, urlsafe_b64encode
from pathlib import Path

KEY_ID = 'main'
ALG = 'rsa-v1_5-sha256'
ROLLBACK = 'rollBackToEmbedded'
SIGNED = {
    'manifest': ('signed-manifest.json', 'signed-manifest.sig'),
    'directive': ('signed-directive.json', 'signed-directive.sig'),
}
_ID = re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
# Python's own table of types, never the machine's (/etc/mime.types): the same folder gives the same bytes anywhere.
_TYPES = mimetypes.MimeTypes()


def serialize(obj: dict) -> bytes:
    """The exact bytes of a part's body: what is signed is what is sent. ASCII only (the app's Arabic name as \\u
    escapes), so no reading of a charset on the way can change a byte the signature covers."""
    return json.dumps(obj, separators=(',', ':')).encode()


def _sha256(data: bytes) -> str:
    return urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()


def _asset(path: Path, *, url: str, content_type: str, ext: str) -> dict:
    data = path.read_bytes()
    return {
        'hash': _sha256(data),
        'key': hashlib.md5(data).hexdigest(),  # noqa: S324 (expo-updates' name for a file it keeps, not a security hash)
        'contentType': content_type,
        'fileExtension': ext,
        'url': url,
    }


def read_update(folder: Path) -> dict | None:
    """update.json, or None when the folder has none that reads: a folder still being uploaded, or not an update."""
    try:
        info = json.loads((folder / 'update.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or not _ID.fullmatch(str(info.get('id', ''))):
        return None
    if not isinstance(info.get('createdAt'), str) or info.get('directive') not in (None, ROLLBACK):
        return None
    return info


def kind_of(info: dict) -> str:
    return 'directive' if info.get('directive') == ROLLBACK else 'manifest'


def build_manifest(folder: Path, root: Path, base_url: str) -> dict:
    """The manifest of the update in `folder`, its files addressed under `base_url` as they lie under `root`."""
    info = read_update(folder)
    if info is None or kind_of(info) != 'manifest':
        raise ValueError(f'{folder}: no update.json of an update')
    platform = folder.parent.name
    files = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))['fileMetadata'][platform]
    base = f"{base_url.rstrip('/')}/{folder.relative_to(root).as_posix()}"
    launch = _asset(folder / files['bundle'], url=f"{base}/{files['bundle']}", content_type='application/javascript',
                    ext='.bundle')
    assets = []
    for each in files.get('assets', []):
        ext = f".{each['ext']}" if each.get('ext') else ''
        content_type = _TYPES.guess_type(f'asset{ext.lower()}')[0] or 'application/octet-stream'
        assets.append(_asset(folder / each['path'], url=f"{base}/{each['path']}", content_type=content_type, ext=ext))
    return {
        'id': str(uuid.UUID(info['id'])),
        'createdAt': info['createdAt'],
        'runtimeVersion': info.get('runtimeVersion') or folder.parent.parent.name,
        'launchAsset': launch,
        'assets': assets,
        'metadata': {},
        # expo-constants reads `Constants.expoConfig` from here when the app runs an update: without it the About
        # screen's version would read empty.
        'extra': {'expoClient': info.get('expoClient') or {}},
    }


def rollback_directive(info: dict) -> dict:
    return {'type': ROLLBACK, 'parameters': {'commitTime': info['createdAt']}}


def signature_header(body: bytes, private_key_pem: bytes) -> str:
    # Imported here: the server never signs, and needs none of it.
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    key = serialization.load_pem_private_key(private_key_pem, password=None)
    signature = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
    return f'sig="{b64encode(signature).decode()}", keyid="{KEY_ID}", alg="{ALG}"'


def read_signed(folder: Path, kind: str) -> tuple[bytes, str] | None:
    """The signed answer the publisher left in `folder` (its body and its signature's header), or None."""
    body_name, signature_name = SIGNED[kind]
    try:
        body, signature = (folder / body_name).read_bytes(), (folder / signature_name).read_text(encoding='ascii').strip()
    except (OSError, UnicodeDecodeError):
        return None
    # It goes out as a header: one line of printable characters, or nothing.
    return (body, signature) if re.fullmatch(r'[ -~]+', signature) else None


def sign_update(folder: Path, *, root: Path, base_url: str, key_pem: bytes) -> str:
    """Write the signed answer beside the update in `folder`; returns its kind ('manifest' or 'directive')."""
    info = read_update(folder)
    if info is None:
        raise ValueError(f'{folder}: no update.json that reads')
    kind = kind_of(info)
    body = serialize(rollback_directive(info) if kind == 'directive' else build_manifest(folder, root, base_url))
    body_name, signature_name = SIGNED[kind]
    (folder / body_name).write_bytes(body)
    (folder / signature_name).write_text(signature_header(body, key_pem) + '\n', encoding='ascii')
    return kind


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='app_manifest')
    commands = parser.add_subparsers(dest='command', required=True)
    sign = commands.add_parser('sign', help='sign a staged update in its folder')
    sign.add_argument('folder', type=Path)
    sign.add_argument('--root', type=Path, required=True, help='the staging root: APP_UPDATES_ROOT on the server')
    sign.add_argument('--base-url', required=True, help='where nginx serves that root (https://…/app/updates)')
    sign.add_argument('--key', type=Path, required=True, help='the code-signing private key (PEM)')
    args = parser.parse_args(argv)
    kind = sign_update(args.folder.resolve(), root=args.root.resolve(), base_url=args.base_url,
                       key_pem=args.key.read_bytes())
    print(f'[ota] signed the {kind} in {args.folder}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
