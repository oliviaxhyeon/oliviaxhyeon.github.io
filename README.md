# Jimin Hyeon, personal site

One page of plain HTML and one CSS file. No build step. Open `index.html` in a browser to preview.

## Layout

`index.html` holds everything: header, About, Projects, Work Experience, Education, Leadership, Skills and Contact. The Writing section is written but commented out, so it stays hidden until there is a post.

## Change the photo

Replace `avatar.jpg` in the project root with a square photo.

## Add a project

1. In `index.html`, copy one `.row` block in the Projects section.
2. Edit the year, title, links and description.
3. Put screenshots in `images/` and point each `img` at its file.

## Add a post

1. Copy `posts/first-post.html` to a new file in `posts/`. The sample itself is never uploaded.
2. Edit the title, date and text.
3. In `index.html`, remove the comment markers around the Writing section and point a `.row` at the new file.

## Add the resume PDF

Put the file in the project root as `resume.pdf`, then uncomment the Resume (PDF) line in the header of `index.html`.

## Deploy on GitHub Pages

1. Push this folder to a public GitHub repo (free accounts need it public for Pages).
2. Go to Settings > Pages.
3. Choose to deploy from the `main` branch, root folder.
4. Save. The site appears at the URL shown there.

## Drug shortage project

The page at `projects/drug-shortages/` reads `data.json` in the same folder. To refresh it:

1. On healthproductshortages.ca, run a search and choose Export results, then unzip the download.
2. In `projects/drug-shortages/`, run `python3 -I build_data.py <shortage_report_export.csv> <discontinuation_report_export.csv>`.
3. Commit the new `data.json`. Keep the raw CSVs out of the project.
