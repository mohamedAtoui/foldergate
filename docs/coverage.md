# Coverage and output contract

## What is inspected

| Surface | Static scan | Trigger extraction / emulation |
|---|---|---|
| Supported Cursor/Claude rule files | Invisible Unicode and case collisions | Not executed |
| `.mcp.json`, `.cursor/mcp.json`, `.cursor/rules/mcp.json`, `.vscode/mcp.json` | Local/unapproved server commands | Selected local/unapproved launchers |
| `.vscode/tasks.json` | `runOn: folderOpen` tasks | Matching command and arguments |
| `.claude/settings.json`, `.claude/settings.local.json` | Lifecycle hooks | Parsed hook commands |
| `.devcontainer/devcontainer.json` | Six lifecycle command keys | Not currently extracted |
| Repository executables | Root tool shadows and selected script extensions | Not automatically executed |

The six Dev Container keys are `initializeCommand`, `onCreateCommand`,
`updateContentCommand`, `postCreateCommand`, `postStartCommand`, and
`postAttachCommand`. Detection is configuration-based; editor trust settings,
user approval, extension versions, and the host environment determine execution.
Trigger extraction is narrower than scanning and does not launch an actual IDE.
JSONC handling also differs between the scanner and trigger parser.

## What defang changes

Defang creates a separate copy and reports removed/modified paths. It removes
copied symlinks before touching configuration, strips known invisible rule
characters, removes flagged MCP entries and lifecycle hooks, disables task
`runOn` settings, removes root executable shadows and Windows executable-script
indicators, and clears executable bits on other flagged Unix scripts.

Source files are not changed. Output may not be the source, its ancestor, or a
child of the source. An existing output directory is replaced, so choose a
separate disposable destination. Defangging a benign project with no supported
indicators preserves file contents and permissions.

A rescan with the same rules should find no supported indicators on the committed
fixtures. This is a regression contract for these transformations, not a security
certification. Defangging can disable legitimate automation; inspect the change
report and restore needed workflows only after review.

## What is not guaranteed

The scanner does not audit arbitrary application code, dependencies, downloaded
packages, model instructions, all editor plugins, or every configuration format.
Allowlisted launchers are not an audit of the packages they execute. A visible
prompt injection may pass rules focused on invisible text. Unknown triggers can
remain. Some ordinary executable scripts are flagged intentionally.

## Evaluation provenance

`fixtures/evaluation.json` is a public, self-authored regression corpus. Labels
were assigned from each fixture's stated purpose; no production repositories or
real secrets are included. “Hostile” means an intentionally suspicious fixture,
including harmless `echo` lifecycle commands. Nothing is executed by evaluation.

Rates use repository cases as denominators: FPR = FP/(FP+TN), FNR = FN/(FN+TP).
The test set contains 6 negatives and 9 positives. Treat those counts as fixture
coverage only. Add independently sampled real-world cases before making a
population-level precision/recall claim.
