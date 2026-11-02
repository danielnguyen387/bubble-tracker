# Bubble Tracker Plan Review and Claude Implementation Prompt

## Review of the supplied plan

The product direction is sound: a four-step wizard addresses the current usability problem, while an Advanced section can preserve the existing controls. The plan should be corrected in several places before implementation.

### Technical points to resolve

1. **Research does not validate the proposed single-camera accuracy.** She et al. describe a high-speed stereo-camera system; the reported 1–2% accuracy belongs to that system and its measurement conditions. It should not be presented as evidence that a one-camera ellipsoid estimate in this app has comparable accuracy. [She et al., 2022](https://arxiv.org/abs/2112.07414). Hart and Conci's paper assumes no bubble overlap. The 2%/10%/14% figures quoted in the plan appear in its related-work discussion, not as validation results for this app. [Hart and Conci, 2024](https://www.scitepress.org/Papers/2024/124335/124335.pdf)

2. **Pixel-only mode currently cannot report crossings.** In `flow.py`, crossing events are only added when a volume is available. With no calibration, the app therefore cannot fulfill the promise to report pixel measurements and crossing counts. Track crossings must be represented separately from volume-bearing flow events.

3. **The wizard must control playback.** The GUI currently starts playback when analysis finishes. It needs to stop at Step 2 so the user can calibrate and place the line; playback should begin at Step 4.

4. **The new volume model must be consistent everywhere.** Some detailed CSV output calls the sphere formula directly. If ellipsoid is the default, the dashboard, per-track and per-frame CSVs, chart, `summary.json`, and `BAO_CAO.txt` must all use and identify the same model. Label hourly and daily projections as extrapolations from the clip's mean flow.

5. **The uncertainty range is assumption-based.** A ±1 px estimate does not cover refraction, bubble depth relative to the calibration plane, overlap, tracking errors, or segmentation bias. Label it as a range under the stated pixel-error assumptions, not as a statistical confidence interval. For ellipsoids, propagate uncertainty through both projected dimensions and the calibration scale.

6. **Calibration and line reuse must respect video context.** Calibration depends on the camera, zoom, and measurement plane; a counting line depends on the video and ROI. Save the line per video. Offer a prior calibration for explicit confirmation; do not silently apply it to another video. Treat the proposed 0.0005–5 mm/px range as a warning requiring confirmation rather than a hard block.

7. **Depth conversion needs clear labeling.** At 10 m depth, the ideal-gas pressure factor is about 1.97 for fresh water under standard assumptions. Label the output as volume converted to surface pressure and state the constant-temperature assumption.

The project folder currently has no Git metadata. `validate.py` checks the tracking pipeline on synthetic footage; it does not validate the new flow calculations or accuracy on real footage. The code inspection was read-only; no tests were run for this review.

## Prompt for Claude Code

```text
You are working directly in the Bubble Tracker project at `T:\PROJECT\BUBBLE DETECT`. Read any project instructions that apply, then inspect `README.md`, `gui.py`, `flow.py`, `bubbletrack.py`, `run.py`, `test_flow.py`, `validate.py`, and `VALIDATION.md`. Implement the four-step wizard and the improvements described below.

The product decisions in this prompt are already approved. Proceed without asking me to reconfirm them. Raise only genuine blockers. This app is for local use and does not need an EXE; continue launching it with `mo_giao_dien.bat`.

### 1. Four-step wizard

- Step 1: Choose a video and analyze it. When analysis completes, move to Step 2 and keep playback paused.
- Step 2: Calibrate, offer the previous calibration for explicit user confirmation, or allow skipping calibration. Skipping must retain pixel measurements and crossing counts while clearly marking physical volume and flow as unavailable.
- Step 3: Propose a counting line at 60% of the measurement ROI height. Let the user confirm it or move it.
- Step 4: Show results and start playback. Allow navigation back to completed steps.
- Keep the existing functions available under a collapsed “Advanced” section: label modes, ROI selection, processing parameters, bubble table and selection, charts, annotated-video saving, ruler, playback controls, and keyboard shortcuts.
- Add in-app step instructions, a help window, first-launch help with a saved “Do not show again” choice, and short tooltips.

### 2. Measurement behavior

- Use the ellipsoid model by default, with a sphere option in Advanced. The detector already provides `major`, `minor`, and `angle`; preserve those fields through `flow.py`. Derive projected horizontal and vertical diameters from the ellipse orientation. Under the assumption that the bubble is rotationally symmetric around the vertical axis, use `V = π/6 × D_horizontal² × D_vertical`.
- Treat this as a one-camera approximation. Document the symmetry assumption and the limits of estimating depth from one view. Do not imply that the app has the accuracy reported by stereo-camera studies.
- Use median valid measurements over a track. Ensure the dashboard, chart, per-track/per-frame CSVs, `summary.json`, and `BAO_CAO.txt` all use the selected volume model consistently.
- Separate track crossings from volume-bearing flow events so pixel-only mode can report crossings without reporting physical volume or flow.
- Infer the dominant rise direction from the median vertical velocity of eligible tracks. Image coordinates use +y downward. If there is insufficient evidence for a dominant direction, use `any` and disclose that choice.
- Add a default 0.5 mm minimum bubble size after calibration. Apply it to flow calculations only; retain the detections for viewing.
- Flag a track when its observed area changes by more than 2× between consecutive observations. Keep flagged tracks in the volume total and report the fraction of volume associated with flagged tracks.
- Warn when the estimated motion exceeds one bubble diameter per frame. Account for the actual frame gap between observations.
- Show an uncertainty range based on the assumed ±1 px calibration-length and bubble-boundary errors. Propagate the error through both ellipsoid dimensions and the calibration scale. Describe it as an assumption-based estimate, not a statistical confidence interval.
- Add optional water depth, default 0 m. Convert each measured volume using `V_surface = V_depth × (P_atm + ρgh) / P_atm`. State that the conversion assumes constant temperature and ideal-gas behavior. Label the pressure reference clearly.
- Add `per_hour_L = mean_flow × 60` and `per_day_L = mean_flow × 1440`. Label these as projections based on the clip's mean flow.

### 3. Settings, exports, and documentation

- Store help dismissal, the most recent calibration, and per-video counting lines in `settings.json`. Offer a saved calibration for confirmation; never silently apply it to a different video. Handle missing, malformed, or invalid settings safely.
- Add a Vietnamese `BAO_CAO.txt`. Include video, calibration, model, direction, bubble count, total volume, mean flow, hourly/daily projections, leak intervals, depth conversion, quality warnings, and limitations. Add corresponding fields to `summary.json`.
- Update the README with the four-step quick start and measurement assumptions/limitations.
- Keep `bubbletrack.py` and `run.py` unchanged if possible. Existing detections already carry the shape fields needed by the new model. If a technical blocker requires changing either file, explain why in the final summary.
- Create a Desktop shortcut named “Bubble Tracker” targeting `mo_giao_dien.bat`, with the project folder as its working directory. If the environment prevents writing the shortcut outside the project folder, complete the remaining work and report that limitation.
- Do not delete, move, or modify any existing MP4 or M4A files. Mention potential cleanup candidates in your final summary for a separate decision.

### 4. Implementation and verification

Work in small phases: flow calculations and focused tests; consistent exports; wizard and settings; then documentation, shortcut, and GUI verification. Keep the app runnable after each phase.

Add tests for: an ellipsoid with projected diameters 4×2 mm versus a 4 mm sphere; crossing counts without calibration; up/down/automatic direction; minimum-size filtering; suspicious-track marking; uncertainty bounds; the 10 m pressure factor (approximately 1.97); and hourly/daily projections.

Run `python test_flow.py` and `python validate.py`. Smoke-test the GUI with `examples/real/pixabay_bubbles.mp4`: complete all four steps; check step indicators, measurements, Advanced toggle, settings save/reuse, and every exported file. If GUI automation is available, save screenshots of each step for review. Otherwise, state exactly which checks could not be automated and provide a manual checklist. Never claim a check passed unless it was actually performed.

In your final response, summarize changed files, test results, screenshot paths, whether the shortcut was created, and remaining limitations. Do not claim the quantitative results have been validated on real footage.
```
