# Simple and loosely coupled

The owner's rule, for every repository and every task: always keep the structure as simple and as loosely coupled as possible.

- Each part (page, script, module, generator, workflow) does one job.
- Parts depend on each other only through what they publish (data files, `data-*` attributes, a shared module's functions, a workflow's inputs), never on how another part works inside.
- Behaviour needed in several places, such as one map on several pages, is written once and shared, not rewritten per page or per file.
- Choose the simpler design. Add a layer, a dependency or an abstraction only when the task needs it.

## No unused code

- Keep nothing that nothing uses: CSS rules no page matches, functions, scripts, templates, data files, settings, workflow steps and dependencies that no part calls or reads.
- When a change leaves something unused, delete it in the same pull request.
- When you find unused code that was there before, delete it in a pull request of its own and say so in the report. This rule asks for that deletion, so it is not extra work under `only-what-was-asked.md`.
- Before deleting, search the whole repository (and the repositories that read it, such as shared workflows) for every use, including names built from strings and files opened only in CI.
