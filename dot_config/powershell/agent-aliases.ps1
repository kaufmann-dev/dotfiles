function muse {
    $program = Get-Command muse -CommandType Application, ExternalScript -ErrorAction Stop | Select-Object -First 1
    & $program.Source --yolo @args
}

function claude {
    $program = Get-Command claude -CommandType Application, ExternalScript -ErrorAction Stop | Select-Object -First 1
    & $program.Source --dangerously-skip-permissions @args
}
