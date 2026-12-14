# Jimin Hyeon, personal site

One page of plain HTML and one CSS file. No build step. Open `index.html` in a browser to preview.

## Layout

`index.html` holds everything: header, About, Projects, Writing, Work Experience, Education, Contact. Full blog posts live in `posts/`. Edit the placeholder text, links and the `you@example.com` and `your-username` values.

## Change the avatar

Put a square photo in the project root and name it `avatar.jpg`. It is not included, so the circle stays gray until you add it.

## Add a project

1. In `index.html`, copy one `.row` block in the Projects section.
2. Edit the year, title, links and description.
3. Put the screenshot in `images/` and point the `img` at it. The three placeholders expect `images/project-1.jpg`, `project-2.jpg` and `project-3.jpg`, which you supply.

## Add a post

1. Copy `posts/first-post.html` to a new file in `posts/`.
2. Edit the title, date and text.
3. In the Writing section of `index.html`, copy one `.row` and point its link at the new file.

## Add the resume PDF

Put your file in the project root and name it `resume.pdf`. The Resume (PDF) pill points to it.

## Deploy on GitHub Pages

1. Push this folder to a public GitHub repo (free accounts need it public for Pages).
2. Go to Settings > Pages.
3. Choose to deploy from the `main` branch, root folder.
4. Save. The site appears at the URL shown there.
