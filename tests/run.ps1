$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
$previous = $env:SONA_TEST_WAV
try {
    Add-Type -AssemblyName System.Speech
    $clip = Join-Path ([IO.Path]::GetTempPath()) ("sona-" + [guid]::NewGuid() + ".wav")
    $voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
    try {
        $voice.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::NotSet,
            [System.Speech.Synthesis.VoiceAge]::NotSet, 0, [cultureinfo]"en-US")
        $voice.SetOutputToWaveFile($clip)
        $voice.Speak("Welcome to the audio transcription test. The meeting starts at nine o'clock on Monday morning. Please remember to bring your notebook.")
    } finally {
        $voice.Dispose()
    }
    $env:SONA_TEST_WAV = $clip
    & .\.venv\Scripts\python.exe -m unittest discover -v
    if ($LASTEXITCODE) { throw "Tests failed." }
} finally {
    if ($clip -and (Test-Path -LiteralPath $clip)) { Remove-Item -LiteralPath $clip }
    $env:SONA_TEST_WAV = $previous
    Pop-Location
}
