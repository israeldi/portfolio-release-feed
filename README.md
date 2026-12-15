# Updates from Israel Diego

Follow [the public update list](https://israeldi.github.io/portfolio-release-feed/) or subscribe to [the Atom feed](https://israeldi.github.io/portfolio-release-feed/feed.xml). The list brings together portfolio additions, Echoes of Eden uploads, and Reconcile and Flamingo release notes.

GitHub Actions reads the four public source feeds every six hours and publishes an updated copy on GitHub Pages. A source error fails the refresh before publication so subscribers retain the previous snapshot. The workflow runs with GitHub's built-in permissions and uses no service tokens.

Run `python3 build_feed.py` to verify the public sources and write the HTML and Atom outputs under `_site/`.
