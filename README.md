# Updates from Israel Diego

Follow [the public update list](https://israeldi.github.io/portfolio-release-feed/) or subscribe to [the Atom feed](https://israeldi.github.io/portfolio-release-feed/feed.xml). The list brings together portfolio additions, Echoes of Eden uploads, Reconcile and Flamingo release notes, product walkthroughs, R tutorials, and the current Nib’s Little Kitchen App Store release.

Browse [product releases and walkthroughs](https://israeldi.github.io/portfolio-release-feed/products/), [Echoes of Eden videos](https://israeldi.github.io/portfolio-release-feed/echoes/), or [free Python and R lessons](https://israeldi.github.io/portfolio-release-feed/learning/). Each collection links to its own Atom feed. The [Free learning feed](https://israeldi.github.io/portfolio-release-feed/learning.xml) links to runnable examples and articles at their original locations. The R tutorial site supplies its own [full-text RSS feed](https://israeldi.github.io/r-tutorials/feed.xml). The [sitemap](https://israeldi.github.io/portfolio-release-feed/sitemap.xml) lists all four public collections.

Import the [three-topic subscription list (OPML)](https://israeldi.github.io/portfolio-release-feed/subscriptions.opml) in a compatible feed reader, or use Copy URL beside any individual feed on the public site. The bundle contains products, Echoes of Eden videos, and free learning.

GitHub Actions reads the public sources every six hours and publishes an updated copy on GitHub Pages. A source error fails the refresh before publication so subscribers retain the previous snapshot. The workflow runs with GitHub's built-in permissions and uses no service tokens.

Run `python3 build_feed.py` to verify the public sources and write the HTML, Atom, and sitemap outputs under `_site/`.
