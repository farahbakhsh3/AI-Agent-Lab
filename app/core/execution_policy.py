import os


class ExecutionBlockedError(RuntimeError):
    '''Raised whenever code execution is requested without an approved sandbox.'''


class ExecutionPolicy:
    '''Fail-closed execution policy; this module intentionally starts no process.'''

    def __init__(self, enabled: bool = False) -> None:
        self._enabled = enabled

    def capabilities(self) -> dict[str, object]:
        return {
            'enabled': self._enabled and os.name == 'nt' and False,
            'platform': 'windows' if os.name == 'nt' else os.name,
            'backend': 'windows-native',
            'isolation_ready': False,
            'docker_required': False,
            'wsl2_required': False,
            'reason': 'Execution is blocked until a Windows OS-level isolation boundary has passed security validation.',
        }

    def require_execution(self) -> None:
        capabilities = self.capabilities()
        if not capabilities['enabled'] or not capabilities['isolation_ready']:
            raise ExecutionBlockedError(str(capabilities['reason']))
