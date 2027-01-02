'use strict';

// Read-only observation from the authoritative tooling checkout.
module.exports = async ({github, context, core}) => {
  try {
    const parameters = {...context.repo, request: {timeout: 15000}};
    const {data: repository} = await github.rest.repos.get(parameters);
    const pulls = await github.paginate(github.rest.pulls.list, {
      ...parameters, state: 'open', per_page: 100,
    });
    if (typeof repository?.archived !== 'boolean' ||
        !(repository.pushed_at === null || typeof repository.pushed_at === 'string') ||
        !Array.isArray(pulls) || pulls.some(pr =>
          typeof pr?.head?.ref !== 'string' || typeof pr.html_url !== 'string')) {
      throw new Error('Invalid activity response');
    }
    const candidate = pulls.find(pr => pr.head.ref.startsWith('agent/maintenance-'));
    const outputs = {
      repo_archived: String(repository.archived),
      last_pushed_at: repository.pushed_at ?? '',
      has_open_maintenance_pr: String(Boolean(candidate)),
      open_maintenance_pr_url: candidate?.html_url ?? '',
      open_maintenance_branch: candidate?.head.ref ?? '',
    };
    for (const [name, value] of Object.entries(outputs)) core.setOutput(name, value);
  } catch {
    // github-script logs thrown errors; retain a fixed, value-free failure instead.
    core.setFailed('Repository activity is unavailable or invalid.');
  }
};
