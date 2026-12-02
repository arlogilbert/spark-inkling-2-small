# Manual setup

The same steps as [AGENTS.md](../AGENTS.md), as commands. `<CONFIG>` is your private copy of the upstream config,
`<ROOT>` the install folder on the Sparks, and `spark1` to `spark4` your SSH names in rank order.

```bash
# 1. Stock recipe (see the upstream README for the fabric and the full quick start)
git clone --branch v0.3 https://github.com/swbiggart/inkling2-sparks
cd inkling2-sparks/recipe/inkling2-tp4
cp hosts.conf.example <CONFIG>        # set HOSTS and ROOT
./setup.sh <CONFIG> --release <V0.3_RELEASE_URL> --sha256 <V0.3_RELEASE_SHA256>   # values from the upstream README

# 2. Build the patched engine (needs Docker; any Spark works)
cd /path/to/spark-inkling-2-small
scripts/build-b64.sh --recipe /path/to/inkling2-sparks

# 3. Install on all four
cd /path/to/inkling2-sparks/recipe/inkling2-tp4
./setup.sh <CONFIG> stop
for h in spark1 spark2 spark3 spark4; do
  ssh "$h" 'cd <ROOT>/bin && cp -p tensorfold-native tensorfold-native.v03 && cp -p tf-inkling2-decode tf-inkling2-decode.v03'
  scp /path/to/spark-inkling-2-small/build-b64/bin/tensorfold-native \
      /path/to/spark-inkling-2-small/build-b64/bin/tf-inkling2-decode "$h:<ROOT>/bin/"
  ssh "$h" 'sha256sum <ROOT>/bin/tensorfold-native <ROOT>/bin/tf-inkling2-decode'
done
cat /path/to/spark-inkling-2-small/configs/b64-overrides.conf >> <CONFIG>

# 4. Start and check
./setup.sh <CONFIG> config start
./setup.sh <CONFIG> status
curl -s http://127.0.0.1:8890/v1/models      # on spark1, or through an SSH tunnel

# 5. Benchmark (after one more restart)
python3 /path/to/spark-inkling-2-small/scripts/bench_ink.py --url http://127.0.0.1:8890 --model <MODEL_ID> --out runs/b64.json
```

Roll back: stop, copy the `.v03` files back over the new ones on all four, remove the appended lines from
`<CONFIG>`, start.
