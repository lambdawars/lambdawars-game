# Lambda Wars game: rules for coding agents

These rules are for Claude and other coding agents working in this repo.

## Git

- `dev` collects finished work and `master` holds releases. Both are protected: nobody pushes to them
  directly, every change goes in through a pull request.
- Start each change on a new branch made from `dev`:
  - `feature/<short-name>` for a new feature or change
  - `fix/<short-name>` for a bug fix
- Push the branch and open a pull request into `dev`. Every review thread must be resolved before it can
  merge.
- Only repo admins update `master`.

## Versions

- Versions use `MAJOR.MINOR.PATCH`:
  - bug fixes only → PATCH (`1.4.2` → `1.4.3`)
  - at least one new feature → MINOR (`1.4.2` → `1.5.0`)
  - breaking or very large changes → MAJOR (`1.4.2` → `2.0.0`)
- The version only changes as part of a release. Agents don't change version numbers or create tags.
- The build number is the commit count, `git rev-list --count HEAD`. It isn't stored in a file.

## Changelog

- Every pull request into `dev` that changes something players notice adds a line to `CHANGELOG.md`
  under `## Unreleased`, in the same branch.
- Group lines under `### Added`, `### Fixed` and `### Changed`. Leave out a group when it's empty.
- One short, plain line per change, written for a player, e.g. "Fixed rebels not entering bunkers". No file
  names, function names or other internal details.
- Don't edit the sections of versions that are already released.

## Builds and releases (planned)

> **Planned, not built yet.** None of the workflows below exist. Until they do, nothing is pushed to Steam
> automatically and there is no Release workflow to run. Remove this note when they land.

GitHub Actions will make the Steam builds from this repo, on a self-hosted Linux runner. The engine repo
won't push to Steam: engine changes reach Steam when their compiled DLLs are merged into `dev` here, in
`lambdawars/bin/`.

### Dev builds

- Every merge into `dev` will build the game and upload it to the `dev` beta branch on Steam.
- Whatever is merged into `dev` then goes to testers, so only merge work that is ready to be tested.

### Releases

- A repo admin will start a release by hand: Actions → Release → Run workflow. It asks for the version
  number.
- The workflow will then:
  1. move everything under `## Unreleased` in `CHANGELOG.md` into a section for that version,
  2. commit "Release <version>" on `dev`,
  3. merge `dev` into `master` and tag the merge `v<version>`,
  4. build the game and upload it to the `staging` beta branch on Steam.
- Setting the build live on the public branch stays a manual step in Steamworks.
- Agents don't run the Release workflow or merge into `master`.

## Python (`lambdawars/python/`)

Write what the file next to you already writes.

- Indent with 4 spaces.
- Split client and server code the way the file already does: `if isserver:` and `if isclient:`.
- No type hints.
- A module docstring only where that file, or the files around it, already has one.

### Docstrings

In `lambdawars/python/core` and `lambdawars/python/wars_game`, a method that other code calls gets a
docstring in the shape the file already uses. In `core` that is a summary sentence, then `Args:` when the
method takes arguments:

```python
def NotificationEnt(name, ent, filter=filter):
    """Send a notification for an entity with throttling.

    Args:
        name (str): Notification name.
        ent: Entity to notify about.
        filter: Recipient filter.
    """
```

- Some older `wars_game` files document parameters with `@type` instead. A new method in one of those files
  uses `@type` too.
- Don't convert a file from one docstring shape to the other.
- Don't add docstrings across a file you weren't asked to change.

## Files to leave alone

- Don't edit or rebuild `.vpk` files, including `lambdawars/python/pythonlib_dir.vpk`. It is generated from
  the engine repo (`src/thirdparty/scripts/create_lib_pak.py`).
- Keep the encoding of the language files in `lambdawars/resource/` as it is. `lambdawars_english.txt` and the
  other `lambdawars_<language>.txt` files are UTF-16 LE with a BOM; most `lambdawars_ui_*.txt` files are not.
  Don't resave a file with a tool that changes its encoding. If a task needs a new string, check the file's
  encoding first and keep it.

## Scope

- Change only the code the task needs. Don't reformat or tidy the code around it.
