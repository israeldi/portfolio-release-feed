# Updates from Israel Diego

Follow [the public update list](https://israeldi.github.io/portfolio-release-feed/) or subscribe to [the Atom feed](https://israeldi.github.io/portfolio-release-feed/feed.xml). The list brings together portfolio additions, Echoes of Eden uploads, Reconcile and Flamingo release notes, product walkthroughs, R tutorials, and the current Nib’s Little Kitchen App Store release.

Subscribe to [product releases and walkthroughs](https://israeldi.github.io/portfolio-release-feed/products.xml) or [Echoes of Eden videos](https://israeldi.github.io/portfolio-release-feed/echoes.xml) if you prefer one subject. The R tutorial site supplies its own [full-text RSS feed](https://israeldi.github.io/r-tutorials/feed.xml).

GitHub Actions reads the public sources every six hours and publishes an updated copy on GitHub Pages. A source error fails the refresh before publication so subscribers retain the previous snapshot. The workflow runs with GitHub's built-in permissions and uses no service tokens.

Run `python3 build_feed.py` to verify the public sources and write the HTML and Atom outputs under `_site/`.
