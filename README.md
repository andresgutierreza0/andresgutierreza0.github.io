# Andrés Gutiérrez – personal website

A small static site in the style of the [Miniport](https://html5up.net/miniport) template by HTML5 UP, split into several pages:

- **Profile** (home page)
- **Projects**, with one page for each project
- **Writings**, with one page for each writing

The pages are plain HTML files, so GitHub Pages can serve them as they are. A short Python script generates the pages from the files in `content/`, which means a new project is one folder and a new writing is one file.

## Add a project

1. Copy the folder `content/projects/_template` and rename the copy, for example `content/projects/my-robot`. The folder name becomes the address (`/projects/my-robot/`).
2. Put the project's pictures in that folder.
3. Edit `project.md`. The lines above the `---` line set the card and page details, and the text below it is the project description, written in Markdown:

| Line | What it does |
| --- | --- |
| `title` | Project name (required) |
| `summary` | One sentence for the project card and the top of the page (required) |
| `image` | Cover picture for the card, a file in the same folder (required) |
| `image_alt` | Description of the cover picture for screen readers |
| `order` | Position in the list. Lower numbers come first |
| `status` | A small label such as `Completed` or `In progress` |
| `tags` | Comma-separated tags |
| `video` | A YouTube link, shown as an embedded video |
| `gallery` | Pictures shown under the text, one `file \| caption` per line |
| `draft: true` | Keeps the project off the site until you remove the line |

4. Run `python build.py` (see below) and check the result.

## Add a writing

1. Copy `content/writings/_example.md` to a new file, for example `content/writings/my-first-post.md`.
2. Fill in `title`, `date` (`YYYY-MM-DD`) and `summary`, write the text in Markdown, and delete the `draft: true` line.
3. Run `python build.py`.

If a writing needs pictures, make a folder instead (`content/writings/my-first-post/`) with the text in `post.md` and the pictures next to it.

Files and folders whose name starts with an underscore are ignored by the build.

## Build and preview

```
pip install -r requirements.txt
python build.py            # generates the pages
python build.py --serve    # generates the pages and previews them at http://localhost:8000
```

`index.html`, `404.html`, `projects/` and `writings/` are generated every time, so change `content/` or `templates/` rather than editing them directly. Commit them to the repository after building, since GitHub Pages serves exactly what is in the repository.

## Where things are

| Path | What it holds |
| --- | --- |
| `content/site.json` | Your name, email, social links, profile text and skills |
| `content/projects/` | One folder per project |
| `content/writings/` | One Markdown file (or folder) per writing |
| `templates/` | The HTML layout of each kind of page |
| `assets/css/site.css` | Styles added on top of the Miniport stylesheet |
| `assets/images/` | Your profile photo |

## Credits

Design based on [Miniport](https://html5up.net/miniport) by [HTML5 UP](https://html5up.net), released under the [CCA 3.0 license](https://html5up.net/license) (see `assets/HTML5UP-LICENSE.txt`). Icons by [Font Awesome](https://fontawesome.com).
