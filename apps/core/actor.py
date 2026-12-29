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

    def can_change_task(self, client_id, people=()):
        """May this actor tick or cancel a task of this client? The same rule as the task list
        (tasks.queries.visible_tasks).

        A task with no client is the whole team's (D-190). A freelancer changes only their own: `people` are the one
        it was given to and the one who wrote it (D-188).
        """
        if self.sees_all_clients:
            return True
        if self.role == Role.FREELANCER.value and self.user_id not in people:
            return False
        return client_id is None or client_id in self.client_ids
