# Before publishing FinGuard AI

This is an independent AI-assisted portfolio research prototype. Review the code, change and understand it, and ensure you have rights to publish it. This checklist records the review steps for publishing or updating the repository.

- Read the README, interview guide and evaluation evidence. Run the project, all tests and at least one evaluation yourself.
- Review every committed file, including the synthetic dataset generator, fictional policy corpus and benchmark JSON. Do not include real transactions, credentials, API keys, downloaded third-party model weights, generated SQLite databases or model binaries.
- Check dependency and model terms separately. This project does not choose a license on your behalf. The publicly downloaded Qwen weights and llama.cpp runtime were used for local benchmarks and are not redistributed.
- Create your new repository at https://github.com/new. Choose the name `FinGuardAI` and public visibility only after review. The GitHub Actions file runs offline Python checks; the remote workflow has not yet been run.
- From the extracted project root:
  ```powershell
  git init
  git add .
  git status --short
  git diff --cached --stat
  git commit -m "Add reproducible FinGuard AI research prototype"
  git branch -M main
  git remote add origin https://github.com/gana16priya-png/FinGuardAI.git
  git push -u origin main
  ```
- Verify the actual public URL in a signed-out browser and check that README, metrics and source files are visible. If the user name or repository name differs, use the actual URL.
- Verify that the resume repository URL resolves publicly before submitting the PDF, and update it if the final repository name differs.
- Document your own changes, actual technical contributions and any use of AI assistance. Do not imply the project is affiliated with PayPal or that the synthetic benchmark is production fraud performance.
