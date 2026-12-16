import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const inject = ['skills'];

const name = 'exam-revision';
const root = new URL('./', import.meta.url);
const skillPath = fileURLToPath(new URL('SKILL.md', root));

export function apply(ctx) {
  // Share the existing portable workflow. Only the DSH entry point needs the
  // extra instructions for resolving the interpreter and package resources.
  const text = readFileSync(skillPath, 'utf8').replace(/\r\n/g, '\n');
  const header = /^---\n([\s\S]*?)\n---\n/.exec(text);
  if (!header || !header[1].split('\n').includes(`name: ${name}`)) {
    throw new Error('Expected the exam-revision skill in SKILL.md');
  }
  const guide = readFileSync(new URL('dsh/guide.md', root), 'utf8').trim();
  const body = text.slice(header[0].length).trim();
  if (!guide || !body) throw new Error('Missing exam revision instructions');

  ctx.skills.register({
    name,
    description: '期末复习。将 PDF、Word、PPTX 课件整理成带出处的详细或精简讲义、考前速查和练习卷，答案单独保存。可继续已有复习包。试用 /exam-revision 用自带示例。Build or resume course-based study notes and practice papers with separate answers.',
    source: 'runtime',
    invocation: { userInvocable: true, modelInvocable: true },
    path: skillPath,
    resourceBase: { kind: 'directory', path: fileURLToPath(root) },
    content: `${guide}\n\n${body}`,
  });
}
