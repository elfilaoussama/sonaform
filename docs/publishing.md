# Publishing Sonaform

## Release approval

Build and test on local machines. GitHub hosts the public source and approved downloads. No GitHub Actions runner is required.

1. Update `VERSION` in `sona/runtime.py` and the heading and highlights in `.github/release-notes.md`. Use a version higher than the last public release. Keep the release candidate private until the maintainer approves sharing it.
2. On each target machine, check out the same commit. Follow the [build guide](development.md#build-installers) with a clean build folder. Test the installed app, a transcription and the update menu. Build for Windows x64, Ubuntu x64 and both Mac architectures. Combine the Mac builds using the steps below.
3. Collect the three installers and their matching `.sha256` files in a fresh directory. Verify each checksum against the builder’s output. On Ubuntu, run `sha256sum -c -- *.sha256` there, then `cat -- *.sha256 > SHA256SUMS.txt`. Run `bash /path/to/packaging/sign-release.sh FINGERPRINT` with the project key available locally. Keep the private key outside Git.
4. Include the Velopack full packages from each Windows and Mac build and the matching local `releases.CHANNEL.json` indexes. For a delta build, seed `build/velopack/CHANNEL` with the last published full package and its release index before packaging. For each channel (`win`, `osx-arm64`, `osx-x86_64`, `linux`), pipe the protected signing seed to `python packaging/sign_update.py PATH_TO_FILES CHANNEL` on the signing machine. Include `--base PREVIOUS_VERSION` only for a delta from a verified public predecessor. Retain the private key outside the checkout. Back it up securely before distributing the first installer. A fork must create its own key and change the public key in `sona/delivery.py`. The signed files expire after one year. Refresh them before expiry if the release remains current.
5. From the repository root, run `python .github/prepare-draft.py PATH_TO_FILES`. This checks installers, APT signatures and signed update packages without uploading anything. It uses GnuPG and Bash, via Ubuntu-22.04 in WSL on Windows.
6. Only after approval to share the release, push the reviewed commit to main. With the GitHub CLI authenticated, append `--stage` to upload to a draft for the current main commit. The command refuses published versions, existing tags and drafts targeting a different commit. It never publishes.
7. Review the draft, signing status and installer versions. After explicit approval, publish as the latest stable release at the tested commit. Check the tag, downloads and APT update. Confirm that an earlier notification-enabled version sees the release and that the current version offers no update. Update the Flatpak source pin.

The [download page](https://elfilaoussama.github.io/sonaform/#downloads) checks published stable releases on page load and every 15 minutes while visible. Each button follows the highest version with an uploaded installer for that platform. Drafts and previews are excluded. Check the page after publishing. The site lives on the gh-pages branch and does not require a build workflow.

If the maintainer approves a Windows and Ubuntu release with Mac staying on an earlier version, include only those two installers in the signed checksum list. Supply `--previous-mac X.Y.Z` to both verification and staging. Keep the previous Mac installer public on its original release with its checksum. For 1.1.1 and earlier, retain both disk images.

For a bad release, stop distribution and prepare a higher patch version. Keep the prior stable packages available for recovery.

## Microsoft Store

Use the [MSIX submission route](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options). Microsoft signs the package after certification. Direct downloads need their own publisher signature. Keep the warning for unsigned downloads.

Install the Windows SDK or set `SONAFORM_MAKEAPPX` to the absolute path of the x64 MakeAppx.exe from Microsoft.Windows.SDK.BuildTools. Verify the Microsoft signature before use. The validation build unpacks the MSIX, compares the application files and runs a local transcription. This does not test an installed package identity. Before release, test an installed flight with the real Store identity, verify that Help shows managed updates and check that the app never offers its standalone updater or executable add-ons.

On Windows, run `python packaging/build.py --store validation` for a test MSIX. Before a submission, reserve the name in Partner Center. Set `STORE_NAME`, `STORE_PUBLISHER` and `STORE_DISPLAY_NAME` in the local build environment to the assigned package identity, publisher including CN=, and publisher display name. Run `python packaging/build.py --store submission`. Submit the resulting package through Partner Center for certification. Keep validation builds out of Releases.

## Windows and Mac

Keep the notices about unsigned builds accurate. Windows publisher verification and Apple notarization are separate from the signed checksum list. Test the Windows setup and the installed program. Verify the combined Mac installer on both architectures under Gatekeeper before sharing a new Mac release.

### One Mac installer

1. Build each native app privately with `python packaging/build.py`. Keep the two update feeds separate so installed apps receive smaller, matching updates.
2. Put both generated ZIP files from `build/mac` and their SHA-256 files together in `build/mac` on macOS. Run `python packaging/mac_installer.py`. The build checks the versions and executable architectures, creates a single offline package and asks Apple Installer to confirm the selected component.
3. Test the same `release/Sonaform-VERSION-macos.pkg` on Apple silicon and Intel macOS 14 or later. Verify installation to Applications, launch, bundled speech recognition, export and the matching update channel. The portable build checks on other systems only exercise the selection rules.
4. Use the final signed or unsigned package as appropriate for the approved release and generate checksums after signing. Keep the two temporary archives private.

## Flatpak

Update the pinned Debian URL, SHA-256 and AppStream release metadata in `packaging/flatpak` together. Use a local Linux machine with Flatpak Builder and the matching Freedesktop SDK and platform.

```sh
app=io.github.elfilaoussama.Sonaform
flatpak-builder --user --repo=build/flatpak-repo build/flatpak-export "packaging/flatpak/$app.yml"
flatpak build-bundle build/flatpak-repo Sonaform.flatpak "$app"
```

Test offline transcription, file selection, editing and exports before submitting to Flathub.
