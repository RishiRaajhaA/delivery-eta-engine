# Proposed release commands — do not execute before explicit approval

No remote write or merge into main has been performed. First resolve/accept the unknown official prediction format, kickoff data-layer change, starter origin, registration/submission and exact freeze date/time/timezone. Current repository visibility is public; no permission change is needed for public access.

Run in `C:\Users\Karthikeya\Downloads\ValueHealth_Track-B\delivery-eta-engine-final`. Use the approving member's own Git identity. No force-push, branch deletion or history rewrite is needed.

After approval, publish the reviewed integration branch:

```powershell
git status --short
git fetch origin
git switch integration/final
git log -1 --format='%H %s'
git merge-base --is-ancestor origin/main integration/final
# Stop if the tree is dirty, the reviewed head differs, or the ancestry command fails.
# A changed remote main requires reviewed integration and regression checks first.
git push --set-upstream origin integration/final
```

Then, only if approval also explicitly includes merging and publishing main:

```powershell
git switch main
git pull --ff-only origin main
git merge --no-ff integration/final -m "merge: integrate verified Track B final submission"
.\.venv\Scripts\python.exe -m pytest module_1_ml/tests module_2_backend/tests module_3_evaluation/tests tests -q
# Stop if any test fails. Check the accepted model/prediction checksums again.
git push origin main
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

The local/remote main hashes must agree. The final merge commit must satisfy the organizer-confirmed deadline. These commands do not rescore labels or regenerate predictions. Health/version verification after serving should show the final main merge SHA and `v1.0.0-integration.1`. Stop for any unexpected remote change, conflict or failure; do not force-push.

An approved GitHub pull-request merge is also possible, but the commands above describe the exact local merge route and were not executed during closure.
