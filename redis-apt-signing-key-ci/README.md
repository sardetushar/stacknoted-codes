Existing exact Dockerfile and guarded key-download procedure from the reviewed Redis guide. Run in a disposable Debian image; build targets `redis-check` and `wrong-signer` (second build is expected to fail). The server shell snippet is provided for manual review. No system APT settings are modified by the recovery audit.

Read the full guide: https://stacknoted.com/blog/redis-apt-signing-key-ci/
