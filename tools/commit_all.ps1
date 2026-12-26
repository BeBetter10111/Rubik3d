# Commits every changed file separately, in dependency order. Never pushes.
#   powershell -ExecutionPolicy Bypass -File tools\commit_all.ps1 -DryRun   (preview only)
#   powershell -ExecutionPolicy Bypass -File tools\commit_all.ps1
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'

# Added at the end of every message. Set to '' to leave it out.
$Trailer = 'Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>'

# Messages for files committed for the first time; the order is the commit order.
$Plan = [ordered]@{
    '.gitignore'                              = 'chore: ignore virtual environments and build output'
    'SPEC.md'                                 = 'docs: add project specification'
    'pyproject.toml'                          = 'build: add project metadata and pinned dependencies'
    'src/rubik3d/__init__.py'                 = 'feat: add rubik3d package with version'
    'src/rubik3d/core/__init__.py'            = 'feat(core): add core package'
    'src/rubik3d/core/moves.py'               = 'feat(core): add move table and notation parser'
    'src/rubik3d/core/cube.py'                = 'feat(core): add integer cube state and facelets'
    'src/rubik3d/core/scramble.py'            = 'feat(core): add scramble generator'
    'src/rubik3d/core/history.py'             = 'feat(core): add undo and redo history'
    'tests/test_core.py'                      = 'test(core): cover moves, facelets, scramble and history'
    'src/rubik3d/core/session.py'             = 'feat(core): add game modes, timer and action rules'
    'tests/test_session.py'                   = 'test(core): cover session states and locked actions'
    'src/rubik3d/solver/__init__.py'          = 'feat(solver): add solver package'
    'src/rubik3d/solver/cubie.py'             = 'feat(solver): convert facelets to cubies and coordinates'
    'src/rubik3d/solver/tables.py'            = 'feat(solver): generate and cache move and pruning tables'
    'src/rubik3d/solver/two_phase.py'         = 'feat(solver): add two-phase IDA* search'
    'src/rubik3d/solver/path.py'              = 'feat(solver): add verified solution path for hints'
    'src/rubik3d/solver/worker.py'            = 'feat(solver): run solver in a separate process'
    'tests/test_solver.py'                    = 'test(solver): cover random cubes, cache and worker process'
    'src/rubik3d/resources.py'                = 'feat: add asset lookup for source and frozen builds'
    'assets/shaders/background.vert'          = 'feat(render): add background vertex shader'
    'assets/shaders/background.frag'          = 'feat(render): add background gradient shader'
    'assets/shaders/body.vert'                = 'feat(render): add cubie body vertex shader'
    'assets/shaders/body.frag'                = 'feat(render): add cubie body lighting shader'
    'assets/shaders/sticker.vert'             = 'feat(render): add sticker vertex shader'
    'assets/shaders/sticker.frag'             = 'feat(render): add sticker lighting shader'
    'src/rubik3d/render/__init__.py'          = 'feat(render): add render package'
    'src/rubik3d/render/gl_utils.py'          = 'feat(render): add shader and instanced mesh helpers'
    'src/rubik3d/render/mesh.py'              = 'feat(render): add rounded cubie and sticker meshes'
    'src/rubik3d/render/camera.py'            = 'feat(render): add orbit camera'
    'src/rubik3d/render/renderer.py'          = 'feat(render): draw the cube with color palettes'
    'src/rubik3d/render/animator.py'          = 'feat(render): add action queue and layer animation'
    'src/rubik3d/input/__init__.py'           = 'feat(input): add input package'
    'src/rubik3d/input/picking.py'            = 'feat(input): pick stickers with a mouse ray'
    'src/rubik3d/input/drag.py'               = 'feat(input): turn layers by dragging'
    'src/rubik3d/input/keyboard.py'           = 'feat(input): add keyboard bindings'
    'tests/test_input.py'                     = 'test(input): cover drag, animation queue and keys'
    'src/rubik3d/storage.py'                  = 'feat: save settings, session and statistics'
    'tests/test_storage.py'                   = 'test: cover missing, corrupt and outdated data files'
    'assets/fonts/OFL.txt'                    = 'chore(assets): add font license'
    'assets/fonts/BeVietnamPro-Regular.ttf'   = 'feat(assets): add Be Vietnam Pro Regular font'
    'assets/fonts/BeVietnamPro-SemiBold.ttf'  = 'feat(assets): add Be Vietnam Pro SemiBold font'
    'assets/shaders/ui.vert'                  = 'feat(ui): add interface vertex shader'
    'assets/shaders/ui.frag'                  = 'feat(ui): add rounded rectangle and text shader'
    'src/rubik3d/ui/__init__.py'              = 'feat(ui): add ui package'
    'src/rubik3d/ui/draw.py'                  = 'feat(ui): add draw list and glyph atlas'
    'src/rubik3d/render/ui_renderer.py'       = 'feat(render): draw interface quads'
    'src/rubik3d/ui/theme.py'                 = 'feat(ui): add colors and sizes'
    'src/rubik3d/ui/toolkit.py'               = 'feat(ui): add immediate-mode widgets'
    'src/rubik3d/ui/strings.py'               = 'feat(ui): add Vietnamese texts'
    'src/rubik3d/ui/panels.py'                = 'feat(ui): add panels, timer and popups'
    'tests/test_ui.py'                        = 'test(ui): cover widgets, texts and font coverage'
    'tools/make_icon.py'                      = 'feat(tools): add icon generator'
    'assets/icon.ico'                         = 'feat(assets): add application icon'
    'src/rubik3d/dialogs.py'                  = 'feat: add native error dialog'
    'src/rubik3d/app.py'                      = 'feat: connect everything in the main loop'
    'src/rubik3d/cli.py'                      = 'feat: add command line, logging and smoke test'
    'src/rubik3d/__main__.py'                 = 'feat: add entry point'
    'tests/test_isolation.py'                 = 'test: keep graphics libraries out of the solver process'
    'rubik3d.spec'                            = 'build: add PyInstaller configuration'
    'build.ps1'                               = 'build: add Windows build script'
    'tools/commit_all.ps1'                    = 'chore(tools): add one-commit-per-file script'
    'README.md'                               = 'docs: add README'
}

function Invoke-Git {
    # Windows PowerShell turns redirected stderr into errors, so leave stderr alone.
    $output = & git -c core.safecrlf=false @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') failed with exit code $LASTEXITCODE" }
    $output
}

function Stop-Script([string]$Reason) {
    Write-Host "Stopped: $Reason" -ForegroundColor Red
    exit 1
}

[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false  # file names from git
Set-Location (Split-Path $PSScriptRoot -Parent)

$branch = Invoke-Git branch --show-current
if (-not $branch) { Stop-Script 'no branch is checked out.' }
if ($branch -in 'main', 'master') { Stop-Script "you are on '$branch'. Switch to a work branch first." }
foreach ($name in 'MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply') {
    if (Test-Path (Invoke-Git rev-parse --git-path $name)) {
        Stop-Script 'a merge, rebase, cherry-pick or revert is in progress. Finish it first.'
    }
}
if (Invoke-Git diff --cached --name-only) {
    Stop-Script 'some files are already staged. Commit them or run: git restore --staged .'
}

# "XY path" entries separated by NUL, so spaces and accents need no unquoting.
$status = (Invoke-Git status --porcelain -z --untracked-files=all --no-renames) -join "`n"
$changes = @{}
foreach ($entry in $status.Split([char]0)) {
    if ($entry) { $changes[$entry.Substring(3)] = $entry.Substring(0, 2) }
}
$known = @($Plan.Keys | Where-Object { $changes.ContainsKey($_) })
$others = @($changes.Keys | Where-Object { -not $Plan.Contains($_) } | Sort-Object)
$files = $known + $others
if (-not $files) { Write-Host 'Nothing to commit.'; exit 0 }

$count = 0
foreach ($file in $files) {
    $state = $changes[$file]
    $message = if ($state -eq '??') {
        if ($Plan.Contains($file)) { $Plan[$file] } else { "chore: add $file" }
    } elseif ($state -like '*D*') { "chore: remove $file" }
    elseif ($file -like '*.md') { "docs: update $file" }
    else { "chore: update $file" }

    $count++
    Write-Host ('[{0}/{1}] {2}  <- {3}' -f $count, $files.Count, $message, $file)
    if ($DryRun) { continue }
    Invoke-Git add -- ":(literal)$file"
    $arguments = @('commit', '--quiet', '-m', $message)
    if ($Trailer) { $arguments += @('-m', $Trailer) }
    Invoke-Git @arguments
}

if ($DryRun) {
    Write-Host "Dry run: $count commits would be created on '$branch'. Nothing was changed."
} else {
    Write-Host "Created $count commits on '$branch'. To upload them: git push" -ForegroundColor Green
}
