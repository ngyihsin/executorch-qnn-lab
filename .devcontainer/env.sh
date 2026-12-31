# Source this file before you run a lab. The Codespace does it for you.
LAB_HOME="${LAB_HOME:-$HOME/qnn-lab}"
export QNN_SDK_ROOT="$LAB_HOME/sdk/qairt/2.51.0.260929"
export LD_LIBRARY_PATH="$QNN_SDK_ROOT/lib/x86_64-linux-clang:/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
. "$LAB_HOME/venv/bin/activate"
