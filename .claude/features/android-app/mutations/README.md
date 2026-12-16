# android-app mutation specs

Each item that adds tested logic has a spec here, named after its kanban id. A spec breaks the code on
purpose, one mutation at a time, and runs the named JVM unit tests; every mutation must be KILLED (a
test failed), COMPILE (the compiler refused it) or HUNG.

```
python3 -I .claude/scripts/mutate-android.py .claude/features/android-app/mutations/TASK-00N.json --dry-run
python3 -I .claude/scripts/mutate-android.py .claude/features/android-app/mutations/TASK-00N.json
```

Each run calls `./gradlew :app:testDebugUnitTest --tests <pattern>` from `android/`, so it takes a
few seconds per mutation once the Gradle daemon is warm. The spec format is described at the top of the
script.

Line numbers drift as later items add code. The script follows an anchor that moved (its only
occurrence, or the one nearest the old line) and says so; `--update` writes the new lines back. The
nearest occurrence can be a different, duplicate line, so check moved mutations with `--dry-run`.

`TASK-003.json` is the script's own proof, not a test of the app: its second mutation is meant to
SURVIVE (to show a pass is reported), so that spec exits 1 by design.
