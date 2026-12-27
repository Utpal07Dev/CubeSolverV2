# CubeSolverV2 project instructions

## Maintain PROJECT_GUIDE.md

Whenever you create, modify, rename, move or delete application code, assess
the impact on the root `PROJECT_GUIDE.md`. Update affected sections in the
same task. If the guide is missing, flag the gap and create the relevant
sections when the task permits.

Make focused edits. Preserve accurate manual writing unless the user asks
for its removal. Keep explanations beginner-friendly and technically deep.
Distinguish proposals from implemented behavior. Never include credentials,
API keys, passwords or other secrets.

## Keep documentation synchronized

- Update the repository tree, structure diagrams, Markdown links and source
  links after file changes, including moves and renames. Revalidate affected
  source line references whenever lines shift, even for unchanged functions.
- Keep architecture and execution flow descriptions, Mermaid diagrams and
  function call graphs aligned with the implementation.
- Document every new function in the guide's existing format. Include a
  unique anchor, source link and lines, exact signature, purpose, parameters,
  return values, linked callers and callees, execution flow and side effects.
- For modified functions, revise descriptions, examples, dependencies and
  time and space complexity as applicable. Explain assumptions and avoid
  guessing about library internals. For removed functions, delete obsolete
  references and revise affected diagrams and explanations.
- Keep API endpoints, request and response schemas, data structures,
  algorithms and mathematical explanations accurate.
- Track the technology stack, dependencies and versions. Explain why each
  new dependency is needed and update setup instructions for dependency changes.
- Maintain environment variable names and purposes, configuration files,
  installation and testing instructions, deployment architecture, security
  and performance considerations, and troubleshooting guidance.

## Verify before completing code changes

1. Inspect staged and unstaged Git diffs and relevant new files. Identify
   every affected guide section, including indirect effects on callers.
2. Check for undocumented functions, stale descriptions, obsolete references,
   broken file links, inaccurate line numbers and outdated architecture diagrams.
3. Update the guide where needed, recheck affected sections against the final
   code and report any verification you could not perform.

## Report after every development task

Summarize code changes, documentation changes, tests performed, documentation
checks performed, and remaining inconsistencies or limitations. If no
documentation update was necessary, explicitly explain why.
