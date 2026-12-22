# The BKK Guide

The website is built from the files in `content/`. Edit those, not the `.html` pages. Changes go live a few minutes after you save.

- **Articles:** `content/articles/`. Delete a file to remove the article. Set a future `date` to schedule one.
- **Archive:** an article moves to the archive by itself six months after its last update. Add `keep: true` to stop that. Updating the article brings it back.
- **Edit with forms, no code:** sign in with GitHub at https://app.pagescms.org and open this repository.
- **Paid lists:** `content/listings/`
- **Banner adverts:** `content/ads.yml`. They start and stop on the dates you set.
- **Site settings, AdSense ID, homepage facts:** `content/site.yml`
- **Visitor and client reports:** https://thebkkguide.com/reports.html
- **Leave your own visits out:** open https://thebkkguide.com/?count=off once on each device.
- **Weekly article instructions:** `WEEKLY.md`

## Adding a Top 10 list for a new city

Copy a file in `content/listings/`, for example to `chiang-mai-cafes.yml`. Change `title`, `url`, `key`, `city`, `topic`, `section`, the short answer, questions and the ten businesses, and upload the photos to `assets/`. The list page, the homepage row, the lists page, search and client reports are created automatically.
