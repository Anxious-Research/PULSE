"""File transcription with the Mac's on-device Dictation service (macOS 26+)."""
import functools
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import threading


_SWIFT = r"""
import Foundation
import AVFoundation
import Speech

@main struct Dictate {
    static func main() async {
        do {
            guard #available(macOS 26, *) else { throw Failure("Requires macOS 26 or later.") }
            let args = CommandLine.arguments
            let requested = args[2].isEmpty ? Locale.current : Locale(identifier: args[2])
            guard let locale = await DictationTranscriber.supportedLocale(equivalentTo: requested)
              else { throw Failure("Choose a language supported by Mac Dictation.") }
            let module = DictationTranscriber(locale: locale, preset: .longDictation)
            if let request = try await AssetInventory.assetInstallationRequest(supporting: [module]) {
                try await request.downloadAndInstall()
            }
            let audio = try AVAudioFile(forReading: URL(fileURLWithPath: args[1]))
            let analyzer = SpeechAnalyzer(modules: [module])
            async let analysis: Void = analyzer.start(inputAudioFile: audio, finishAfterFile: true)
            var lines: [String] = []
            for try await result in module.results {
                lines.append(String(result.text.characters))
            }
            try await analysis
            print(lines.joined(separator: " "))
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }
    struct Failure: LocalizedError {
        let errorDescription: String?
        init(_ message: String) { errorDescription = message }
    }
}
"""
_lock = threading.Lock()


@functools.lru_cache(maxsize=1)
def _helper():
    # Only use our versioned helper in a private directory outside the project.
    cache = Path.home() / "Library/Caches/PULSE/Dictation"
    cache.mkdir(parents=True, mode=0o700, exist_ok=True)
    if cache.is_symlink() or cache.stat().st_uid != os.getuid() or cache.stat().st_mode & 0o022:
        raise PermissionError("Insecure Dictation cache")
    binary = cache / ("dictate-" + hashlib.sha256(_SWIFT.encode()).hexdigest()[:16])
    if binary.is_file() and not binary.is_symlink() and os.access(binary, os.X_OK):
        return binary
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        root = Path(folder)
        source = root / "Dictate.swift"
        source.write_text(_SWIFT, encoding="utf-8")
        subprocess.run(["/usr/bin/swiftc", "-parse-as-library", str(source), "-o", str(root / "dictate")],
                       check=True, capture_output=True, timeout=150)
        (root / "dictate").replace(binary)
    return binary


def _transcribe_macos(file_path, model=None, *, language=None, prompt=None):
    from tools.transcription_common import _error_result, _ok_result
    if platform.system() != "Darwin" or int(platform.mac_ver()[0].split(".")[0]) < 26:
        return _error_result("Mac Dictation requires macOS 26 or later.", provider="macos")
    try:
        with _lock:
            executable = _helper()
        result = subprocess.run([str(executable), str(Path(file_path).resolve()), language or ""],
                                timeout=120, text=True, capture_output=True)
        if result.returncode or not result.stdout.strip():
            return _error_result("Mac Dictation could not recognise this recording. Check Dictation language and assets.",
                                 provider="macos")
        return _ok_result(result.stdout.strip(), "macos")
    except (OSError, subprocess.SubprocessError):
        return _error_result("Mac Dictation unavailable. Check Xcode Command Line Tools and Dictation settings.",
                             provider="macos")
