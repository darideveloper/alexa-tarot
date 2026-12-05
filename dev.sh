#!/bin/bash
# One command: portless URL + web + worker, both in tmux.
# Usage: ./dev.sh   (re-run to re-attach)

# 1. Project Identity — the directory basename is the URL and session name.
PROJECT_NAME=$(basename "$PWD")
SESSION_NAME="${PROJECT_NAME}_dev"

# 2. Re-attach if it is already running
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Session $SESSION_NAME already exists. Attaching..."
    tmux attach -t "$SESSION_NAME"
    exit 0
fi

# 3. Portless initialization. Port 443 and CA trust are one-time setup:
#    sudo env "PATH=$PATH" portless proxy start && sudo env "PATH=$PATH" portless trust
portless proxy start
if ! ss -tln | grep -q ':443 '; then
    echo "WARNING: portless is not on 443 — URLs will include a port (e.g. :1355)."
    echo "Once per machine: portless proxy stop && sudo env \"PATH=$PATH\" portless proxy start"
fi

# 4. Dynamic port detection (prefers portless-injected $PORT, else from 8000)
PORT=${PORT:-8000}
while ss -tuln | grep -q ":$PORT " ; do
    PORT=$((PORT+1))
done

# 5. Virtualenv
VENV_CMD=""
[ -d "venv" ] && VENV_CMD="source venv/bin/activate && "
[ -d ".venv" ] && VENV_CMD="source .venv/bin/activate && "

# 6. Web behind portless + worker in a second window
tmux new-session -d -s "$SESSION_NAME" -n 'web' -c "$PWD" \
    "bash -c '${VENV_CMD}portless $PROJECT_NAME --app-port $PORT -- python manage.py runserver $PORT; read'"
tmux new-window -n 'worker' -c "$PWD" \
    "bash -c '${VENV_CMD}python manage.py worker; read'"
tmux select-window -t "$SESSION_NAME":0
tmux attach -t "$SESSION_NAME"
