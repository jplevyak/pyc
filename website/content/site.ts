import { MODULES } from './libraries';

export const SITE_URL = 'https://pyc-lang.org';
export const GITHUB = 'https://github.com/jplevyak/pyc';
export const DPARSER = 'https://github.com/jplevyak/dparser';
export const RELEASES = 'https://github.com/jplevyak/pyc/releases';

/** The current release: the v* tag the release workflow published. */
export const RELEASE = '0.3.0';
/** The install script, served from website/public/install.sh. */
export const INSTALL_SH = `${SITE_URL}/install.sh`;
/** A release tarball's name, for os linux or darwin and its arch. */
export function releaseName(os: string, arch: string) {
  return `pyc-${RELEASE}-${os}-${arch}`;
}
/** A release tarball's download URL. */
export function releaseTarball(os: string, arch: string) {
  return `${GITHUB}/releases/download/v${RELEASE}/${releaseName(os, arch)}.tar.gz`;
}

/** A link into the repository, e.g. repo('blob/main/README.md'). */
export function repo(path: string) {
  return `${GITHUB}/${path}`;
}

/** Facts quoted on the site, with where each one comes from. Update together. */
export const FACTS = {
  // README.md "The shedskin corpus"; sweep
  // check__default__66045480+212cf549 (2026-12-23)
  corpusTotal: 77,
  corpusCompile: 77,
  corpusRun: 77,
  corpusMatch: 64,
  // README.md "Testing": test_pyc.py on each backend, on Python 3.12 (5cf3fa58, 2026-12-25)
  e2ePass: 809,
  // the rows of content/libraries.ts, one per pyc_lib/ module or package
  libModules: MODULES.length,
};
