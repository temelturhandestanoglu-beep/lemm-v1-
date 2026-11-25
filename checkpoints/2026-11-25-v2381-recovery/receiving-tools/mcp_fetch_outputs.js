// Local-only functions.exec client. Configuration is supplied through store(),
// not interpolated into a shell command. No GitHub mutations or credentials.
(async () => {
  const cfg = load("lemmylevni_output_fetch");
  const repo = "temelturhandestanoglu-beep/lemm-v1-";
  const here = "/workspace/scratch/adbe52c8912d/recovery/build-control";
  const ensure = (ok, why) => { if (!ok) throw new Error(why); };
  ensure(cfg && /^[1-9][0-9]{0,19}$/.test(cfg.run_id) &&
    /^[1-9][0-9]{0,19}$/.test(cfg.run_attempt) &&
    Number.isSafeInteger(cfg.job_id) && cfg.job_id > 0 &&
    /^[0-9a-f]{40}$/.test(cfg.revision) && /^[0-9a-f]{40}$/.test(cfg.product_revision),
    "Missing or invalid reviewed run configuration");
  const out = here + "/recovered-runs/run-" + cfg.run_id + "-" + cfg.run_attempt;
  const context = {repository: repo, ref: "refs/heads/work/v2381-recovery-20261125",
    revision: cfg.revision, product_revision: cfg.product_revision,
    run_id: cfg.run_id, run_attempt: cfg.run_attempt, job: "product-build"};
  function payload(result) {
    ensure(!result.isError, "GitHub read failed");
    if (result.structuredContent !== undefined) return result.structuredContent;
    const blocks = (result.content || []).filter(x => x.type === "text");
    ensure(blocks.length > 0, "GitHub read returned no text");
    const value = blocks.map(x => x.text).join("\n");
    try { return JSON.parse(value); } catch { return value; }
  }
  function apiObject(result) {
    let value = payload(result);
    for (let i = 0; i < 3; i++) {
      if (typeof value === "string") { value = JSON.parse(value); continue; }
      if (value && typeof value.content === "string") { value = value.content; continue; }
      break;
    }
    ensure(value && typeof value === "object", "GitHub metadata response is not an object");
    return value;
  }
  function logText(result) {
    const value = payload(result);
    if (typeof value === "string") return value;
    for (const key of ["logs", "content", "text"]) if (typeof value[key] === "string") return value[key];
    throw new Error("GitHub job logs have an unexpected format");
  }
  function fileObject(result, encoding) {
    const value = payload(result);
    ensure(value && typeof value.content === "string" && /^[0-9a-f]{40}$/.test(value.sha),
      "GitHub file response lacks its immutable blob identity");
    return {content: value.content, sha: value.sha, encoding};
  }
  const initial = await Promise.allSettled([
    tools.mcp__codex_apps__github_fetch({url: "https://api.github.com/repos/" + repo + "/actions/runs/" + cfg.run_id}),
    tools.mcp__codex_apps__github_fetch_workflow_run_jobs({run_id: Number(cfg.run_id), repo_full_name: repo}),
    tools.mcp__codex_apps__github_fetch_workflow_job_logs({job_id: cfg.job_id, repo_full_name: repo}),
    tools.mcp__codex_apps__github_fetch_file({repository_full_name: repo, ref: cfg.revision,
      path: "development/recovery-v2381/source.json", encoding: "utf-8"})
  ]);
  ensure(initial.every(x => x.status === "fulfilled"), "An independent run identity read failed");
  const run = apiObject(initial[0].value);
  const matches = apiObject(initial[1].value).jobs.filter(x => x.id === cfg.job_id);
  ensure(matches.length === 1 && String(matches[0].run_id) === cfg.run_id &&
    String(run.id) === cfg.run_id && String(run.run_attempt) === cfg.run_attempt &&
    run.head_sha === cfg.revision && run.head_branch === "work/v2381-recovery-20261125" &&
    run.repository.full_name === repo && run.repository.private === true,
    "Run or job lookup returned a different identity");
  // The jobs connector intentionally returns summaries. Bind its job to the
  // full independent run record, which carries attempt/head identity.
  const job = {...matches[0], run_attempt: run.run_attempt,
    head_sha: run.head_sha, head_branch: run.head_branch};
  const logs = logText(initial[2].value);
  const sourceFile = fileObject(initial[3].value, "utf-8");
  const receipts = {};
  for (const line of logs.split(/\r?\n/)) {
    const match = line.match(/LEMMYLEVNI_PRIVATE_(STATUS|BUILD|PWSH) (\{.*\})\s*$/);
    if (!match) continue;
    const receipt = JSON.parse(match[2]);
    let kind = match[1].toLowerCase();
    if (kind === "pwsh") {
      const part = receipt.output_ref.match(/\/v2381-(pwsh-[01])-[1-9][0-9]*-[1-9][0-9]*$/);
      ensure(part, "Unknown PowerShell output branch in job log");
      kind = part[1];
    }
    ensure(!receipts[kind] || JSON.stringify(receipts[kind]) === JSON.stringify(receipt),
      "Conflicting immutable output receipts in job log");
    receipts[kind] = receipt;
  }
  ensure(Object.keys(receipts).length > 0, "Job log has no completed private output receipt");
  // Keep only the bounded selected receipt/metadata, never full logs or URLs.
  store("lemmylevni_output_receipts", {context, job_id: cfg.job_id, receipts, out});
  const started = await tools.exec_command({cmd: "python -B -u " + here +
    "/materialize_outputs.py receive --out " + out, tty: true, yield_time_ms: 1000, max_output_tokens: 500});
  ensure(started.session_id && started.output.includes('"ready": true'), "Local receiver did not start");
  const session = started.session_id;
  async function send(message) {
    let result = await tools.write_stdin({session_id: session, chars: JSON.stringify(message) + "\n",
      yield_time_ms: 10, max_output_tokens: 8000});
    let output = result.output;
    for (let attempt = 0; attempt < 8 && !output.includes("\n"); attempt++) {
      result = await tools.write_stdin({session_id: session, chars: "", yield_time_ms: 100, max_output_tokens: 8000});
      output += result.output;
    }
    const lines = output.split(/\r?\n/).filter(x => x.trim().startsWith("{"));
    ensure(lines.length === 1, "Receiver acknowledgement was missing or ambiguous");
    const ack = JSON.parse(lines[0]);
    ensure(ack.ok === true, "Receiver rejected data: " + (ack.error || "unspecified"));
    return ack;
  }
  let transferred = 0;
  try {
    await send({op: "init", context, job, receipts, source_file: sourceFile});
    for (const [kind, receipt] of Object.entries(receipts)) {
      const names = kind === "status" ? ["summary.json"] : ["manifest.json", "summary.json"];
      const results = await Promise.allSettled(names.map(path =>
        tools.mcp__codex_apps__github_fetch_file({repository_full_name: repo,
          ref: receipt.output_commit, path, encoding: "utf-8"})));
      for (let index = 0; index < names.length; index++) {
        ensure(results[index].status === "fulfilled", "Immutable output metadata read failed: " + kind);
        await send({op: "file", kind, path: names[index], commit: receipt.output_commit,
          ...fileObject(results[index].value, "utf-8")});
      }
      if (kind === "status") continue;
      const pending = (await send({op: "missing", kind})).missing;
      notify({phase: "receiving", kind, remaining_fragments: pending.length});
      for (let offset = 0; offset < pending.length; offset += 3) {
        const batch = pending.slice(offset, offset + 3);
        const fetched = await Promise.allSettled(batch.map(path =>
          tools.mcp__codex_apps__github_fetch_file({repository_full_name: repo,
            ref: receipt.output_commit, path, encoding: "base64"})));
        for (let index = 0; index < batch.length; index++) {
          ensure(fetched[index].status === "fulfilled", "Immutable payload read failed: " + kind);
          await send({op: "file", kind, path: batch[index], commit: receipt.output_commit,
            ...fileObject(fetched[index].value, "base64")});
          transferred++;
        }
        if (offset % 21 === 0) notify({phase: "receiving", kind,
          verified_fragments: Math.min(offset + batch.length, pending.length), total_fragments: pending.length});
      }
    }
    store("lemmylevni_output_received", {out, kinds: Object.keys(receipts), new_fragments: transferred});
    text({received: true, out, kinds: Object.keys(receipts), new_fragments: transferred});
  } finally {
    await send({op: "close"});
  }
})();
