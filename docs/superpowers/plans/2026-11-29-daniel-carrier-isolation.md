# Daniel carrier isolation repair

## Scope and evidence

Base: `d38da913800c079f1072d9fb8761a101818a56cc` (complete HF7 source).
The user's request is to fix Daniel and deliver a complete package without a
1.04 rollback or asking the user to run another experiment.

A reproducible integration defect exists in the new Mochi native route. Its
two FFX discovery functions recognize all copies of an FFX basename, including
the private Daniel copy carrier. They attempt to hook create, destroy, query,
configure and dispatch. Daniel's readiness check accepts changed create and
dispatch prologues; those changes can therefore be caused by Mochi alone while
the Daniel host has not installed its own hooks. The carrier's dispatch caller
also belongs to Daniel's output provenance contract and must remain intact.

The controlled-boundary RED observes five hook attempts against the private
carrier and false readiness without host hooks. The baseline is extracted from
the exact source commit, not reconstructed from a prose model.

## Minimal repair

1. Identify the private carrier by the joint presence of its three existing
   public identity/bind/observe exports. Inspect exports without executing them.
2. In the embedded Mochi native build, exclude that module before either FFX
   scanner allocates a tracking slot or installs hooks. Keep ordinary game FFX
   providers and the standalone upstream build unchanged.
3. Preserve Daniel's public API, caller provenance, output receipts, GPU fences,
   retry behavior, quality settings and bootstrap behavior.
4. Retain a regression that runs the actual two scanner bodies and readiness
   check with controlled module enumeration and MinHook boundaries. Compare the
   immutable failing baseline with current source, including incomplete marker
   combinations and load ordering.
5. Update the two upstream adaptation identities, independently review the
   repair, run affected native integration regressions and build the complete
   native DLL from a clean committed snapshot.
6. Assemble a full package using the sealed HF7 payload. Replace the native DLL
   and necessary current metadata/seals, verify every preserved file, and verify
   installation/upgrade/rollback using the existing installer. Preserve exact
   source revisions for reused binaries.

## Separate unresolved incident

The observed PID 5060 incident is an `OptiScalerDx9Host.exe` run. Its source
explicitly prevents the Mochi native DLL route, so this carrier repair is not
proof that its open inner XeFG `Present1` has been fixed. That incident's own
frame fence completed before the open SDK Present. No cross-thread deadlock was
proved, and no timeout or lock change is justified by the retained evidence.

A second investigation found that the previous real-host fixture started with
Provider On, while production starts Off and later publishes On. A new public
API probe covering the real Off-to-On boundary was submitted as GitHub commit
`9c679c37f617e1f8cbc19a582671a86844ce8f21`. Run `46290693528` failed with no
assigned runner and zero steps. The probe did not execute; the reason for the
runner failure is unknown. The new package must not claim actual-host, physical
GPU, game stability or resolution of the PID 5060 Present incident.

No speculative bootstrap change, new F5 feature, full-version rollback or
request for user testing is part of this repair.
