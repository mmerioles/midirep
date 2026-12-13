---
name: checkpoint
description: Save the state of the work to docs/PROGRESS.md so the next session can pick it up. Run before stopping or clearing context.
---

1. Update `docs/PROGRESS.md`:
   - **Now**: what is in progress, and the files it touches.
   - **Next**: what comes after, in order.
   - **Open questions**: anything that needs the user's answer.
   - **Done**: move finished items here, each with its proof.
2. Keep every item to one line. Delete items that no longer matter.
3. Commit it: `docs: checkpoint`.
4. Tell the user it is safe to `/clear`.
