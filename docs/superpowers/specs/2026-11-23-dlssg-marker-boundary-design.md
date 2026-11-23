# DLSSG frame-type marker at the actual forwarding boundary

The FPS incident remains the highest priority and blocks a new package. The
global modulo frame-type classifier is independently proven wrong for short
groups, but a reliable replacement needs output metadata absent from the current
DLSSG bridge. Do not silently disable AntiLag2 or mark all outputs as real.

There is a separate bounded defect: `LocalPresent` calls `dlssg_present()` before
deferred submissions and Daniel's safe-presentation check. A call that never
forwards to native Present can therefore advance the type counter and send a
driver marker. This further desynchronizes any output accounting.

Move the existing notification to immediately before the concrete native
Present/Present1 invocation, after every local rejection/deferral check. Keep
the existing thread/lock, source/provider qualification and original arguments.
Do not add a marker after Present or condition consumption on its return code:
a forwarded call, including an unsuccessful native Present, has already occurred.
Local rejection must emit no marker. No change to generated image data, provider
enablement, latency settings, or the still-unresolved ordinal classifier.

Behavioral tests must execute the actual production forwarding seam for normal
Present and Present1, Daniel deferral, deferred-work failure/exception, original
HRESULT propagation and non-DLSSG/blocked-timeline controls. RED must be a marker
order/count failure against current production, not a stub compilation failure.
No physical GPU/FPS claim follows from these tests.

Capture only the notification intent selected by the original per-call route;
let `dlssg_present()` evaluate its live eligibility and phase at forwarding time.
Re-reading the global provider to choose a new route after deferred work could
add a DLSSG marker to an already-open FSR/XeFG notification pair. Do not cache a
frame type or replace this with a fresh provider guard.

The deferred-work API returns void. Its failure coverage is a controlled thrown
exception at that boundary, with the existing propagation/unwind behavior; no
new production error result or exception recovery is introduced.
