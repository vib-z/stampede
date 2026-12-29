# Stampede website

The [home page](index.html) sends visitors to [v1](v1/index.html) or [v2](v2/index.html) with equal probability. It keeps the query string and fragment. Without JavaScript, visitors can choose either page.

The [Pages workflow](../.github/workflows/pages.yml) publishes this folder when a change to it reaches main. See [Releasing](../RELEASING.md) for the version in the v1 footer.

## Screen brief

Open [Screen brief](screen/index.html) from a local checkout to select frames from a recording. The [guide](../docs/GUIDE.md#start-with-a-screen-recording) explains what the file contains and how to use it.

## Product Hunt discussion

Both footers keep the discussion link inside an HTML comment. After launch, verify the maker and website on the public post. In a reviewed change, replace `POST_URL` in each footer with the exact discussion URL and remove the comment markers around the link. Update [the site test](../tests/test_site.py) to expect the verified link on both pages.
