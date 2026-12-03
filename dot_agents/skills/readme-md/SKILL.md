---
name: readme-md
description: Create, fix, or update a short, scannable README.md from repository evidence, tailored to the project's primary audience and project type, moving technical detail to AGENTS.md or cutting it. Use when writing a README or repairing its content, commands, links, or structure.
---

# README.md

Write a short, simple README that gets the primary reader to their first successful task.
Readers skim, so cut every line that does not help them.

## 1. Gather Evidence

- Use the requested path, otherwise `README.md` at the repository root; read it if it exists.
- Match the request's scope: fix only the relevant content for a targeted repair; restructure
  only when asked or when the reading path does not work.
- Inspect manifests, lockfiles, task runners, build files, `.env.example`, CI, existing docs,
  and representative source files.
- Prefer executable configuration and code over prose when they disagree. Never invent
  capabilities, commands, compatibility promises, or setup requirements.

## 2. Identify the Reader

Infer these from evidence; ask only when the audience is materially ambiguous:

- **Primary audience**: users, adopters, operators, contributors, or maintainers. Serve one;
  add others only where their needs materially differ.
- **Project type**: CLI, library/SDK, application, service/API, infrastructure, template, etc.
- **First successful task**: the smallest meaningful outcome for that reader.

## 3. Structure

- Start with the title, then, when creating or restructuring, a one-line navbar of links
  separated by ` · ` instead of a contents list: anchors for README sections, reference-style
  links for other docs. Wrap long lines.

  ```markdown
  [<Section A>](#<section-a>) · [<Section B>](#<section-b>) · [<Doc A>][<doc-a>]

  [<doc-a>]: <path-or-url>
  ```

- Follow with one or two sentences on what the project is and who it is for.
- Put the first successful task next, preceded only by required prerequisites or safety
  boundaries.
- Order the remaining sections by the reader's next questions. Omit any section that does not
  help a real task.

| Project type          | Show early                                          | Then                                         |
| --------------------- | --------------------------------------------------- | -------------------------------------------- |
| CLI                   | A representative command and its output             | Installation, common workflows, command list |
| Library/SDK           | Installation and a minimal import example           | Core concepts, recipes, API doc links        |
| Application           | What it does and how to try or run it               | Screenshots only when they aid evaluation    |
| Service/API           | How to start or reach it and one successful request | Configuration, authentication, operations    |
| Infrastructure/config | Scope, environment assumptions, safety boundaries   | Apply/deploy, verification, rollback         |
| Template/starter      | Intended users and how to instantiate it            | Included decisions, what to customize        |
| Maintainer-focused    | Purpose and setup                                   | Development loop and verification            |

## 4. Write

- Keep it short and plain. Prefer tables for lookups and comparisons (commands, options,
  environment variables, settings) and bullets for lists and steps. Use prose only for the
  opening description and brief context, never more than three sentences per paragraph.
- Use the repository's actual package manager and commands. Keep examples minimal, runnable,
  and current.
- Mark configuration as required or optional. Split platform instructions only when the
  commands differ.
- Link existing docs instead of duplicating them.
- Never name the domain or URL where the project is hosted, unless the project is public and
  its site serves other people, not just the owner.
- Do not add badges, marketing claims, placeholder sections, exhaustive file trees, or
  contributing, support, security, or license sections without evidence.
- If a Markdown table formatter is available in the agent environment, run it on every table.

## 5. Move or Cut Technical Detail

The README explains how to use the project, not how its code works. Keep only what its reader
needs to install, run, configure, deploy, or verify the project. For everything else, such as
architecture, module layout, code conventions, generated files, and internal tooling:

- Move it to `AGENTS.md` (or the repository's existing agent instructions file) with the
  `agents-md` skill when it changes how an agent should work in the repository.
- Delete it otherwise.

Preserve managed sections owned by other skills, such as `Coolify Deployment` with its sign-in
settings, and other accurate project-specific content. Update stale details in place without
duplicating sections.

## 6. Verify

- Re-read as the primary reader: the first task is obvious and achievable, and nothing is longer
  than it needs to be.
- Verify every command, path, link, and claim against evidence. Run cheap, non-destructive
  commands when practical.
- Update navbar links and anchors for any changed headings.
- Report the path, meaningful changes, what moved to agent instructions or was cut, and the
  verification performed.
