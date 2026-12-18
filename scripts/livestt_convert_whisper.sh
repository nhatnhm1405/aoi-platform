#!/bin/sh
# Convert the original Whisper checkpoints to CTranslate2 for the livestt
# service (issue #85): float16 weights, faster-whisper loads them as int8.
# Run in a throwaway container with $LIVESTT_HOME/models mounted at /out;
# see "Live transcript" in backend/README.md.
set -e
pip install -q --disable-pip-version-check torch --index-url https://download.pytorch.org/whl/cpu
pip install -q --disable-pip-version-check transformers ctranslate2==4.9.2

convert() {
  repo=$1; out=$2
  python - "$repo" "/tmp/src-$out" <<'EOF'
import sys
from huggingface_hub import snapshot_download
from transformers import WhisperTokenizerFast
repo, dst = sys.argv[1], sys.argv[2]
path = snapshot_download(repo, allow_patterns=["*.json", "*.safetensors", "*.bin", "*.txt", "*.model"])
# faster-whisper needs tokenizer.json next to the model (it cannot download offline).
WhisperTokenizerFast.from_pretrained(path).save_pretrained(dst)
print(path)
EOF
  src=$(python -c "from huggingface_hub import snapshot_download; print(snapshot_download('$repo'))")
  rm -rf "/out/$out"
  ct2-transformers-converter --model "$src" --output_dir "/out/$out" --quantization float16 \
    --copy_files preprocessor_config.json
  cp "/tmp/src-$out/tokenizer.json" "/out/$out/tokenizer.json"
  git_rev=$(python -c "from huggingface_hub import HfApi; print(HfApi().model_info('$repo').sha)")
  echo "$repo $git_rev" > "/out/$out/SOURCE"
  ls -la "/out/$out"
}

# ONLY=<output dir> converts just that model.
want() { [ -z "$ONLY" ] || [ "$ONLY" = "$1" ]; }
if want phowhisper-small-ct2; then convert vinai/PhoWhisper-small phowhisper-small-ct2; fi
if want phowhisper-medium-ct2; then convert vinai/PhoWhisper-medium phowhisper-medium-ct2; fi
if want whisper-large-v3-turbo-ct2; then convert openai/whisper-large-v3-turbo whisper-large-v3-turbo-ct2; fi
