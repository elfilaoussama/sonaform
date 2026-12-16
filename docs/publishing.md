# Publishing Sonaform

## Microsoft Store

Run [Microsoft Store package](https://github.com/elfilaoussama/sonaform/actions/workflows/store.yml) in validation mode for a disposable MSIX. The workflow runs the source suite and packaged speech checks, asks MakeAppx to validate the package, unpacks it, compares every app file and runs transcription from the unpacked payload. This does not exercise Windows app registration or Store certification.

For a Store submission, reserve Sonaform in [Partner Center](https://partner.microsoft.com/dashboard) and copy the following public Product identity values to GitHub Actions repository variables.

| Variable | Partner Center field |
| --- | --- |
| `STORE_NAME` | Package/Identity/Name |
| `STORE_PUBLISHER` | Package/Identity/Publisher, including CN= |
| `STORE_DISPLAY_NAME` | Package/Properties/PublisherDisplayName |

Run the workflow with **submission** selected. Submit the resulting MSIX through Partner Center for certification. Keep validation builds out of Releases. The full-trust capability supports the desktop app and its local speech worker. Include the [privacy statement](signing.md#privacy) in the listing.

## Windows downloads

Enable **sign_windows** in [Desktop packages](https://github.com/elfilaoussama/sonaform/actions/workflows/desktop.yml) only after [SignPath](https://signpath.org/terms) approves the project. Require MFA and manual approval. Update the [signing policy](signing.md) with the foundation’s required attribution once service starts.

Configure the GitHub connector, the secret `SIGNPATH_API_TOKEN` and the variables `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT`, `SIGNPATH_POLICY`, `SIGNPATH_APP_CONFIG` and `SIGNPATH_INSTALLER_CONFIG`. Limit each artifact configuration to its single project executable. Enforce the product name Sonaform and the release version. Review each request before approval. The workflow checks the publisher, timestamp and product metadata, repacks the signed application and checks the installed executable again. A failed signing request must block staging.

## Linux and release integrity

Run [Test Flatpak](https://github.com/elfilaoussama/sonaform/actions/workflows/flatpak.yml) to validate the x86_64 bundle. Update the pinned Debian URL, SHA-256 and AppStream release metadata together. Verify file selection, editing and exports on a desktop before submitting to Flathub.

For a new public release follow the [build steps](development.md#build-installers). Keep the private key outside Git. Before publishing a draft, download the Debian package and SHA256SUMS.txt to a clean directory. Compare every listed hash with the corresponding build output and GitHub asset digest. Run `bash /path/to/packaging/sign-release.sh FINGERPRINT` there with the release key available to GnuPG. Upload sonaform.asc, SHA256SUMS.txt.asc, Packages, Packages.gz, Release, Release.gpg and InRelease to the draft. Verify the signatures with the pinned public key before publication. APT follows the latest release, so each new latest release needs all seven files.

For new builds staged with GitHub attestations, verify a downloaded binary with `gh attestation verify FILE --repo elfilaoussama/sonaform`. The original 1.1.0 build predates that workflow.

## Mac

Keep Mac downloads marked experimental until both architectures have a verified Developer ID signature, a notarization ticket attached to the disk image and a clean installation test with Gatekeeper enabled. A project signature on the checksum list cannot replace Apple notarization.
