from dataclasses import dataclass

from apps.accounts.roles import Role


@dataclass(frozen=True)
class Actor:
    """Who is acting, in plain terms the application and domain can use.

    The Django edge builds it from a Membership (see core/actors.py). The rest
    of the code never touches the database to find out what the actor may see.
    """

    user_id: int
    organization_id: int
    role: str
    sees_all_clients: bool
    sees_only_assigned: bool
    client_ids: frozenset

    def can_change_task(self, client_id):
        """May this actor tick or cancel a task of this client? The same rule as the task list
        (tasks.queries.visible_tasks).

        A task with no client is visible to the owner (who sees all clients) and the account manager only.
        """
        if self.sees_all_clients:
            return True
        if client_id is None:
            return self.role == Role.ACCOUNT_MANAGER.value
        return client_id in self.client_ids
