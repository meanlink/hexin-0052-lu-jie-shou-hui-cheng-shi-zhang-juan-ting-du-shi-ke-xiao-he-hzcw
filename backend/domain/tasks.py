from core.errors import DomainError
from domain.planning import plan


def run(conn,kind,payload):
    if kind!="scroll-walkthrough":
        raise DomainError(400,"Unsupported scroll task")
    return plan(conn,payload["card_id"])
