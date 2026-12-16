// One rule for every brain pointer (cases plugin brain_ref, todo `brain` refs, todo_case.brain_ref, the
// tidy script): a relative .md note inside the repo. No absolute, home or drive prefix, no scheme,
// no empty, `..` or hidden (dot) segment, whichever slash the writer used.
export const insideRepo = (v) =>
  typeof v === 'string' && v.endsWith('.md') && !/^([\\/~]|[A-Za-z]:|[A-Za-z][A-Za-z0-9+.-]*:)/.test(v) &&
  !v.split(/[\\/]/).some((p) => p === '' || p.startsWith('.'));
export const NOT_INSIDE_REPO = 'a relative .md path inside the repo (no leading / \\ ~ or drive, no scheme, no .. or hidden segment)';
