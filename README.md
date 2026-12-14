# Jimin Hyeon, personal site

One page of plain HTML and one CSS file. No build step. Open `index.html` in a browser to preview.

## Layout

`index.html` holds everything: header, About, Work Experience, Education, Leadership, Skills and Contact. The Projects and Writing sections are written but commented out, so they stay hidden until there is something to show.

## Change the photo

Replace `avatar.jpg` in the project root with a square photo.

## Add a project

1. In `index.html`, remove the comment markers around the Projects section.
2. Edit the year, title, links and description. Copy the `.row` block for each extra project.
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
