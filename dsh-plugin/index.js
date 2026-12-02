/**
 * dsh-tarot-astrology — zero-dependency Host half.
 *
 * This bundle contributes exactly one Agent Skill and nothing else: no tool, no
 * UI, no Host service. It ships `skills/tarot-astrology/` and registers a skill
 * provider for it, mirroring `@deepseek-ai/dsh-skill-badge`.
 *
 * Why a provider instead of a static skill root: `@deepseek-ai/dsh-skill-filesystem`
 * resolves every root with `path.resolve()` and takes its `bundled` root from the
 * `DSH_BUNDLED_SKILL_DIR` environment variable (src/index.ts:168 and :174-176), so a
 * bundle patch cannot point a skill root at its own package directory. A
 * `resourceBase` computed from `import.meta.url` can, and the registry renders it
 * as "Base directory for this skill: ..." (dsh-skill/src/index.ts:193-198).
 *
 * Loader contract used here: named `apply` + `inject`, which host-plugin.md
 * documents alongside the default service class.
 */

import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const SKILL_DIR = new URL('./skills/tarot-astrology/', import.meta.url)
const SKILL_FILE = new URL('./skills/tarot-astrology/SKILL.md', import.meta.url)

/** `BUNDLED_SKILL_RANK` in dsh-skill/src/index.ts:28. */
const BUNDLED_SKILL_RANK = 600

const CANDIDATE = {
  name: 'tarot-astrology',
  description:
    'Local 78-card tarot engine and natal-chart calculator (Python, standard library) for tarot spreads, card readings, and birth-chart questions.',
  invocation: { modelInvocable: true, userInvocable: true },
  provider: 'tarot-astrology',
  source: 'bundled',
  resourceBase: { kind: 'directory', path: fileURLToPath(SKILL_DIR) },
  rank: BUNDLED_SKILL_RANK,
  locator: SKILL_FILE,
}

const provider = {
  name: 'tarot-astrology',

  /** `SkillProvider.list` — a complete-array shorthand is accepted. */
  async list() {
    return [CANDIDATE]
  },

  /** `SkillProvider.get` — full body, or undefined when it is no longer loadable. */
  async get(candidate) {
    let raw
    try {
      raw = await readFile(candidate.locator, 'utf8')
    } catch {
      return undefined
    }
    return { ...candidate, content: stripFrontMatter(raw) }
  },
}

/** The bundle needs the skill registry; refuse to load without it. */
export const inject = ['skills']

export function apply(ctx) {
  ctx.skills.registerProvider(() => provider)
}

/**
 * The body is served without its YAML front matter: front matter carries discovery
 * metadata (`name`/`description`) that the filesystem provider consumes, while
 * `SkillDefinition.content` is documented as the body after metadata removal
 * (dsh-skill/src/index.ts:86-92). The same file therefore still works if a user
 * copies the directory into `~/.dsh/skills/`.
 */
function stripFrontMatter(text) {
  const match = /^---\r?\n[\s\S]*?\r?\n---[ \t]*\r?\n?/.exec(text)
  return match === null ? text : text.slice(match[0].length)
}
