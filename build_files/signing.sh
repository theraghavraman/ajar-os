#!/usr/bin/bash
# Require a valid cosign signature for every update of this image.
set -xeuo pipefail

: "${IMAGE_REF:?}"
PUBKEY=/etc/pki/containers/ajar-os.pub
install -Dm0644 /ctx/system_files/etc/pki/containers/ajar-os.pub "$PUBKEY"

REGISTRY_HOST="${IMAGE_REF%%/*}"
POLICY=/etc/containers/policy.json
[[ -f $POLICY ]] || echo '{"default":[{"type":"insecureAcceptAnything"}],"transports":{"docker":{}}}' >"$POLICY"

tmp=$(mktemp)
jq --arg ref "$IMAGE_REF" --arg key "$PUBKEY" '
  .transports.docker[$ref] = [{
    "type": "sigstoreSigned",
    "keyPath": $key,
    "signedIdentity": {"type": "matchRepository"}
  }]' "$POLICY" >"$tmp"
cat "$tmp" >"$POLICY"
rm -f "$tmp"

mkdir -p /etc/containers/registries.d
cat >"/etc/containers/registries.d/ajar-os.yaml" <<YAML
docker:
  ${IMAGE_REF}:
    use-sigstore-attachments: true
YAML
jq . "$POLICY"
