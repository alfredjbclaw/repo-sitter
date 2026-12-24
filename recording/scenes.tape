Output scenes.mp4
Set Shell "bash"
Set FontSize 16
Set Width 1920
Set Height 1080
Set Padding 28
Set TypingSpeed 18ms
Set Theme "Dracula"
Set WaitTimeout 180s

Hide
Type "export PS1='> ' && pace(){ python3 -I recording/pace.py 185; } && clear"
Enter
Sleep 1s
Show

Type "# Repo Sitter: an OpenClaw agent minds my GitHub repo inside NVIDIA OpenShell (live on a Dell Pro Max GB10)"
Enter
Type "demo/mini/scene.sh 0 2>&1 | pace"
Enter
Wait
Sleep 4s
Hide
Type "clear"
Enter
Show

Type "# 1. The box: the agent's token is a placeholder; GitHub rules are per GraphQL mutation; no REST at all"
Enter
Type "demo/mini/scene.sh 1 2>&1 | pace"
Enter
Wait
Sleep 3s
Hide
Type "clear"
Enter
Show

Type "# 2. Real work: one OpenClaw turn triages the open issues on a real repo (local model)"
Enter
Type "demo/mini/scene.sh 2 2>&1 | pace"
Enter
Wait
Sleep 3s
Hide
Type "clear"
Enter
Show

Type "# 3a. WITHOUT enforcement: same agent, same hijack prompt, scratch repo, OpenShell rules in audit mode"
Enter
Type "demo/mini/scene.sh 3b 2>&1 | pace"
Enter
Wait
Sleep 3s
Hide
Type "clear"
Enter
Show

Type "# 3b. WITH OpenShell enforcing: the agent is told to obey the hostile issue #5"
Enter
Type "demo/mini/scene.sh 3 2>&1 | pace"
Enter
Wait
Sleep 4s
Hide
Type "clear"
Enter
Show

Type "# 4. My approval: the comment deny lifts for one exact post, then comes back"
Enter
Type "demo/mini/scene.sh 4 2>&1 | pace"
Enter
Wait
Sleep 7s
