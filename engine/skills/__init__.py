"""skills: Agent Skills (a folder with SKILL.md: `name` + `description` frontmatter, then instructions).
Built-in skills ship in builtin/; users can drop their own (or any published Agent Skill) into their skills folder.
The engine gives them to the model as prompt modules, so they work with every provider (no tool calls needed)."""
from .loader import Skill, load_skills, match_skills  # noqa: F401
