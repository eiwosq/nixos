# VS Code migration — initial implementation

Source: windows-backups Apps/VSCode/User/settings.json, keybindings.json, extensions.txt. Fresh removed from editor, terminal and Yazi modules. Original settings parsed as JSONC; 92 settings and 77 keybindings retained/adapted. Removed settings: github.copilot.nextEditSuggestions.enabled, github.copilot.enable, gitblame.inlineMessageEnabled, git-blame.config.showBlameInline, git-blame.config.inlineBlame.hoverMessage.activeLine, terminal.integrated.profiles.windows, terminal.integrated.defaultProfile.windows, security.allowedUNCHosts, launch, dev.containers.defaultExtensions, java.configuration.runtimes, java.jdt.ls.java.home, sonarlint.focusOnNewCode, projectManager.tags, clangd.path, clangd.arguments. Windows launch configuration and Spotless task shortcut deferred until project tasks are ported. Codex CLI retained; editor AI shortcuts deferred. Theme is provisional Dark Modern palette, not exact Atom One Dark. Safer paste warning, workspace trust prompt and deletion confirmation selected. JDK and clangd use Nix paths. Extension candidates are not yet installed; existing three managed extensions retained pending pinned package verification.

| Original extension | Decision |
|---|---|
| akamud.vscode-theme-onedark@2.3.0 | Candidate: verify package availability and compatibility before enabling |
| alefragnani.project-manager@13.1.0 | Candidate: verify package availability and compatibility before enabling |
| chadalen.vscode-jetbrains-icon-theme@2.40.0 | Candidate: verify package availability and compatibility before enabling |
| christian-kohler.path-intellisense@2.10.0 | Candidate: verify package availability and compatibility before enabling |
| davidanson.vscode-markdownlint@0.62.1 | Candidate: verify package availability and compatibility before enabling |
| github.vscode-pull-request-github@0.166.1 | Candidate: verify package availability and compatibility before enabling |
| hediet.vscode-drawio@1.17.0 | Candidate: verify package availability and compatibility before enabling |
| llvm-vs-code-extensions.vscode-clangd@0.6.0 | Managed already |
| magicstack.magicpython@1.1.0 | Exclude: Windows-only, duplicate, or redundant language server/pack |
| mhutchie.git-graph@1.30.0 | Candidate: verify package availability and compatibility before enabling |
| ms-azuretools.vscode-containers@2.5.3 | Candidate: verify package availability and compatibility before enabling |
| ms-python.debugpy@2026.6.0 | Candidate: verify package availability and compatibility before enabling |
| ms-python.python@2026.10.0 | Candidate: verify package availability and compatibility before enabling |
| ms-python.vscode-pylance@2026.4.1 | Exclude: Windows-only, duplicate, or redundant language server/pack |
| ms-python.vscode-python-envs@1.40.0 | Candidate: verify package availability and compatibility before enabling |
| ms-vscode-remote.remote-containers@0.469.0 | Candidate: verify package availability and compatibility before enabling |
| ms-vscode-remote.remote-wsl@1.104.6 | Exclude: Windows-only, duplicate, or redundant language server/pack |
| ms-vscode.cmake-tools@1.24.42 | Managed already |
| ms-vscode.cpp-devtools@0.6.18 | Review separately |
| ms-vscode.cpptools@1.34.4 | Candidate: verify package availability and compatibility before enabling |
| mtxr.sqltools@0.28.6 | Candidate: verify package availability and compatibility before enabling |
| mtxr.sqltools-driver-pg@0.5.8 | Candidate: verify package availability and compatibility before enabling |
| oderwat.indent-rainbow@8.3.1 | Candidate: verify package availability and compatibility before enabling |
| openai.chatgpt@26.1021.22027 | Review separately |
| openai.codex-audio@26.1021.22027 | Exclude: Windows-only, duplicate, or redundant language server/pack |
| redhat.java@1.58.0 | Managed already |
| redhat.vscode-xml@0.29.3 | Candidate: verify package availability and compatibility before enabling |
| redhat.vscode-yaml@2.0.0 | Candidate: verify package availability and compatibility before enabling |
| repreng.csv@1.5.1 | Candidate: verify package availability and compatibility before enabling |
| streetsidesoftware.code-spell-checker@4.10.0 | Candidate: verify package availability and compatibility before enabling |
| streetsidesoftware.code-spell-checker-russian@3.0.1 | Candidate: verify package availability and compatibility before enabling |
| tamasfe.even-better-toml@0.21.2 | Candidate: verify package availability and compatibility before enabling |
| tomoki1207.pdf@1.2.2 | Candidate: verify package availability and compatibility before enabling |
| usernamehw.errorlens@3.30.0 | Candidate: verify package availability and compatibility before enabling |
| vscjava.vscode-gradle@3.18.1 | Candidate: verify package availability and compatibility before enabling |
| vscjava.vscode-java-debug@0.60.0 | Candidate: verify package availability and compatibility before enabling |
| vscjava.vscode-java-dependency@0.27.7 | Candidate: verify package availability and compatibility before enabling |
| vscjava.vscode-java-pack@0.31.2 | Exclude: Windows-only, duplicate, or redundant language server/pack |
| vscjava.vscode-java-test@0.47.0 | Candidate: verify package availability and compatibility before enabling |
| vscjava.vscode-maven@0.46.0 | Candidate: verify package availability and compatibility before enabling |
| yzane.markdown-pdf@2.2.0 | Candidate: verify package availability and compatibility before enabling |
| yzhang.markdown-all-in-one@3.6.3 | Candidate: verify package availability and compatibility before enabling |

No full build or interactive test yet. Verify global i3 shortcut conflicts, extension commands, snippets/tasks and project templates in next pass.

## Agreed follow-up

Manage extensions declaratively with pinned inputs or verified Marketplace VSIX hashes. Keep Codex extension, Codex Audio and CLI; exclude Pylance, C++ DevTools, Remote WSL and IntelliJ IDEA from initial setup. Keep cpptools for GDB with IntelliSense disabled, add Makefile Tools and Bear. Support standalone C17/C++17 files, Make and CMake projects. Python and Java format-on-save disabled; C/C++ enabled. Hide menu/title bar, enable trash and skip ordinary deletion confirmation. Preserve permanent deletion confirmation where supported. Exact theme, full extension inventory, keybindings, launch/tasks and runtime verification remain pending. Do not force clangd compilation database into build/ for Make projects.
