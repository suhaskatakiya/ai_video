# FrameTest AI — Real-World Testing Guide (Phase 9)

## Local Automated Verification
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check app tests alembic
pnpm --dir ..\video-engine run typecheck
pnpm --dir ..\frontend run typecheck
pnpm --dir ..\frontend run build
```

## Video Engine Stress Scenarios Covered
- Portrait (`360×640`, AAC) → `9:16` (`cover`) & `16:9` (`contain`)
- Landscape (`640×360`, AAC) → `1:1` (`cover`)
- Landscape (`640×360`, 60fps, AAC) → `16:9` (`cover`, 30fps output)
- Square silent (`480×480`) → `4:5` (`cover`)
- Very short duration (`1s`) → `1:1` (`cover`)
- Long hook (110+ chars), long caption (120+ chars), and long CTA (45+ chars)
- Corrupted MP4 bytes → rejected cleanly (`remotion_render_failed`, zero MP4 emitted)

## Pilot Founder Acceptance Script
1. Register fresh founder account and confirm Launch Checklist shows `1 / 9`.
2. Create brand, add homeware product with real verified facts, upload a real smartphone MP4 demo.
3. Generate 3 hook variations, verify zero invented certifications/statistics, approve 1 via checklist.
4. Render `9:16` and `4:5`, preview in `/library`, download MP4 (confirm Launch Checklist hits `9 / 9`).
5. Import a real Meta Ads Manager CSV, map ads explicitly, and submit feedback via `/dashboard`.
