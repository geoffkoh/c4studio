# Security

## Reporting a vulnerability

Please report it privately through GitHub: on the repository's
**Security** tab, choose **Report a vulnerability**. Do not open a public
issue for anything that could put users at risk before a fix is out.

Include what an attacker needs (for example "a workspace file someone
opens in the Studio"), what they gain, and the steps or a file that shows
it. You will get an acknowledgement within a week, and the fix is
released as a patch to the latest minor version. The release notes and
the upgrade guide credit the report, unless you would rather they did not.

## Supported versions

Security fixes go into the latest minor release only. Upgrade with
`pipx upgrade c4studio` or `pip install --upgrade c4studio`.

## What c4studio is designed to protect against

c4studio is local-first: one person, on their own machine. There is no
server for many users, no accounts and no sign-in. The main threat it is
built against is **a workspace you did not write**, such as a model
cloned from a repository or a CALM file from a colleague, doing something
other than showing you a diagram.

- **Nothing in a workspace is executed.** `!script`, `!plugin` and other
  constructs that run code in Structurizr are skipped and reported, never
  run. Publish templates are declarative and run no code either.
- **The Studio listens on 127.0.0.1 only**, unless you pass `--host`.
  It then answers only to this machine's own names, so a web page that
  points its own name at your machine is refused.
  It serves the folder you name and refuses paths outside it. `--viewer`
  refuses every request that would change a file.
- **Network access is off unless you ask for it.** The assistant
  (`--assistant`) sends your workspace to Anthropic's API. Dynamic
  perspectives (`--dynamic-perspectives`) poll URLs named in the
  workspace. Neither is on by default, and the configuration file that can
  turn them on is only read from your own configuration folder, never
  from the workspace's folder.
- **Theme, icon and logo URLs are fetched.** A workspace that names one
  makes c4studio request it, as Structurizr does. Only `http` and `https`
  are followed, never `file://`, and only images are embedded.
  `c4 render` and `c4 publish` make the same requests, and nothing else.
- **A published site is self-contained.** It loads nothing from the
  network, runs script only when its template asks for the interactive
  viewer, and that script fetches nothing.
- **Icons from icon packs are shown sandboxed**, since an SVG can carry
  script.

Reports about anything on this list behaving otherwise are the most
useful kind.

## Out of scope

- Exposing the Studio to a network with `--host 0.0.0.0` or similar. It
  has no authentication, by design.
- What the assistant's model suggests. Every edit it proposes is shown
  to you as a diff and applied only if you accept it.
- Vulnerabilities in a dependency that c4studio does not reach. Do
  report one that it does.
