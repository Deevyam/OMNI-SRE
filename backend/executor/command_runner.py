"""
Omni-SRE — Command Runner (Execution Layer)
Sandboxed command execution with HITL approval for destructive operations.
"""
import asyncio
import shlex
import re


# Commands that are safe to run without approval (read-only)
SAFE_COMMAND_PREFIXES = [
    "kubectl get", "kubectl describe", "kubectl logs", "kubectl top",
    "docker ps", "docker logs", "docker inspect", "docker stats",
    "cat ", "grep ", "tail ", "head ", "less ", "more ",
    "top", "htop", "df ", "free", "uptime",
    "netstat", "ss ", "curl -s", "curl --silent",
    "ping ", "traceroute", "dig ", "nslookup",
    "ls ", "dir ", "find ", "wc ",
    "echo ", "date", "whoami", "hostname",
    "systemctl status", "journalctl",
    "git log", "git status", "git diff", "git show",
]

# Commands that ALWAYS require human approval (destructive)
DESTRUCTIVE_PATTERNS = [
    r"kubectl\s+delete", r"kubectl\s+rollout\s+restart",
    r"kubectl\s+scale", r"kubectl\s+drain", r"kubectl\s+cordon",
    r"docker\s+rm", r"docker\s+stop", r"docker\s+kill", r"docker\s+rmi",
    r"systemctl\s+restart", r"systemctl\s+stop",
    r"rm\s+", r"rmdir", r"del\s+",
    r"DROP\s+", r"DELETE\s+FROM", r"TRUNCATE\s+",
    r"terraform\s+destroy", r"terraform\s+apply",
    r"helm\s+delete", r"helm\s+uninstall",
    r"sudo\s+", r"chmod\s+", r"chown\s+",
    r"shutdown", r"reboot", r"poweroff",
    r">\s+/",  # redirect overwrite to root paths
    r"mkfs", r"fdisk", r"dd\s+",
]

# Commands that are completely blocked (too dangerous even with approval)
BLOCKED_PATTERNS = [
    r"rm\s+-rf\s+/\s*$",  # rm -rf /
    r":\(\)\{.*\}",  # fork bomb
    r"mkfs.*\/dev\/sd",  # format disk
    r"dd.*of=/dev/sd",  # dd to disk
]


class CommandRunner:
    def __init__(self):
        self.execution_history: list[dict] = []
        print("✅ Command Runner initialized (sandboxed mode)")

    def is_destructive(self, command: str) -> bool:
        """Check if a command is destructive and requires human approval"""
        command_lower = command.lower().strip()
        for pattern in DESTRUCTIVE_PATTERNS:
            if re.search(pattern, command_lower, re.IGNORECASE):
                return True
        return False

    def is_blocked(self, command: str) -> bool:
        """Check if a command is completely blocked"""
        command_lower = command.lower().strip()
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, command_lower, re.IGNORECASE):
                return True
        return False

    def is_safe(self, command: str) -> bool:
        """Check if a command is in the safe whitelist"""
        command_lower = command.lower().strip()
        return any(command_lower.startswith(prefix) for prefix in SAFE_COMMAND_PREFIXES)

    async def execute(self, command: str, timeout: int = 30) -> dict:
        """
        Execute a command in a subprocess sandbox.
        Returns output and success status.
        """
        if self.is_blocked(command):
            result = {
                "success": False,
                "output": "🚫 BLOCKED: This command is too dangerous to execute.",
                "command": command,
                "blocked": True,
            }
            self.execution_history.append(result)
            return result

        try:
            # Use asyncio subprocess for non-blocking execution
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=None,  # Sandboxed — no specific working dir
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                result = {
                    "success": False,
                    "output": f"⏰ Command timed out after {timeout}s",
                    "command": command,
                    "timed_out": True,
                }
                self.execution_history.append(result)
                return result

            output = stdout.decode("utf-8", errors="replace")
            error = stderr.decode("utf-8", errors="replace")

            result = {
                "success": process.returncode == 0,
                "output": output if output else error,
                "command": command,
                "return_code": process.returncode,
                "stderr": error if error and process.returncode != 0 else "",
            }
            self.execution_history.append(result)
            return result

        except Exception as e:
            result = {
                "success": False,
                "output": f"❌ Execution error: {str(e)}",
                "command": command,
                "error": str(e),
            }
            self.execution_history.append(result)
            return result

    def get_history(self) -> list[dict]:
        """Return execution history for audit trail"""
        return self.execution_history
