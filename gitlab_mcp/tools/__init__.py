"""All GitLab tool functions, collected for easy registration in FastMCP."""
from .projects import TOOLS as PROJECT_TOOLS
from .repository import TOOLS as REPOSITORY_TOOLS
from .issues import TOOLS as ISSUE_TOOLS
from .merge_requests import TOOLS as MR_TOOLS
from .pipelines import TOOLS as PIPELINE_TOOLS
from .search import TOOLS as SEARCH_TOOLS
from .events import TOOLS as EVENT_TOOLS
from .users import TOOLS as USER_TOOLS

ALL_TOOLS = (
    PROJECT_TOOLS
    + REPOSITORY_TOOLS
    + ISSUE_TOOLS
    + MR_TOOLS
    + PIPELINE_TOOLS
    + SEARCH_TOOLS
    + EVENT_TOOLS
    + USER_TOOLS
)

__all__ = ["ALL_TOOLS"]
