# Templates

Each folder here is one template. The API reads them from disk on every request,
so edits show up without a restart. A folder that fails to load is listed with
the reason in `GET /templates` and is never fatal.

```
my-template/
  manifest.json   required
  template.tex    required (or whatever "main" names)
  preview.png     shown in the template library, not compiled
  *.sty, *.cls, fonts/, images/   optional, sent to the compiler as they are
```

Folders and files whose names start with `.` and symlinks are ignored. Folders
starting with `_` are ignored too, for drafts. `_sample/profile.json` is the
fictional profile used for previews and compile checks.

## Starter templates

| id | For | Font | Pages |
| --- | --- | --- | --- |
| `tech` | Software and tech roles: compact, skills near the top | Source Sans Pro | 1 |

Every starter template is original work written for HireMotion. None is
adapted from an existing Overleaf, GitHub or other template. Contributions
must be original too, or carry a license compatible with AGPL-3.0 and say
where they came from.

## Previews and checks

With the LaTeX sandbox running on `localhost:8080`:

```
cd apps/api && uv run python scripts/template_previews.py --write-previews [id ...]
```

This compiles each template with the sample profile, fails if the PDF has more
pages than `page_limit`, and fails unless the PDF's text layer holds the name,
email, every section title (custom ones included) and a bullet in reading
order, which is what an applicant tracking system reads. With
`--write-previews` it writes page 1 to `preview.png`, which must stay well
under the 500 KB file limit.

## Fonts

The sandbox has no network and no system fonts. Load fonts from the TeX bundle
by file name through fontspec:

```latex
\setmainfont{texgyretermes}[Extension=.otf, UprightFont=*-regular,
  BoldFont=*-bold, ItalicFont=*-italic, BoldItalicFont=*-bolditalic]
```

A font or package the sandbox has not cached fails with "not found": add it to
`docker/latex-sandbox/warmup/` and rebuild the image.

Icons, such as fontawesome5's, may decorate contact details but never replace
them: print the email, phone and links as text, so a parser can read them.

## manifest.json

```json
{
  "id": "my-template",
  "name": "My Template",
  "type": "resume",
  "industry": "tech",
  "description": "One column, compact.",
  "author": "Your Name",
  "version": "1.0.0",
  "page_limit": 1,
  "supported_sections": ["summary", "experience", "projects", "education", "skills", "custom"],
  "fonts": ["Lato"],
  "main": "template.tex",
  "section_titles": { "experience": "Professional Experience" },
  "labels": { "present": "Present", "date_separator": " -- " }
}
```

- `id` must match the folder name: lowercase letters, digits and `-`.
- `type` is `resume` (the default) or `cover_letter`.
- `version` is `MAJOR.MINOR.PATCH`.
- `supported_sections` lists the sections the template draws, in their default
  order. Keys: `summary`, `experience`, `projects`, `education`, `skills`,
  `certifications`, `awards`, `volunteering`, `custom`. `custom` stands for all
  of the user's custom sections, in their own order. Anything left out is not
  passed to the template.
- `section_titles` overrides headings for built-in sections. Custom sections
  keep the title the user gave them.
- `labels` sets the words used in dates: `present`, `date_separator`, and
  `months` (12 names, default `Jan` to `Dec`).

Unknown fields are rejected, so a typo is reported instead of ignored.

## Syntax

Templates use Jinja with delimiters that don't clash with LaTeX:

| Jinja | Here |
| --- | --- |
| `{{ value }}` | `<< value >>` |
| `{% for … %}` | `<% for … %>` |
| `{# comment #}` | `<# comment #>` |

LaTeX braces and `%` comments in the template text are left alone. A line that
holds only a `<% … %>` tag leaves no blank line behind. Using a field that does
not exist is an error with its line number, never a silent blank. The template
runs in Jinja's sandbox, so Python internals such as `__class__` are off limits.

## What a template sees

- `profile`: `full_name`, `headline`, `email`, `phone`, `location`, and `links`,
  a list of `{label, url}`.
- `sections`: the sections to draw, in order. Empty and hidden ones are already
  left out, so a template never prints an empty heading. Each section has:
  - `key`: the section key, or `custom:<id>` for a custom section
  - `title`
  - `kind`: `entries`, `skills` or `text`
  - `entries` (for `entries`), `groups` (for `skills`) or `text` (for `text`)
- `sections_by_key`: the same sections by key, for templates that place one
  section somewhere specific, such as `sections_by_key.skills` in a sidebar.
  Check `'skills' in sections_by_key` first: an empty section is not there.

Every item section, built-in and custom, uses the same entry shape:

| Field | Experience | Projects | Education | Volunteering | Certifications | Awards | Custom |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `title` | job title | name | institution | role | name | title | title |
| `subtitle` | company | role | degree, field | organization | issuer | issuer | subtitle |
| `location` | ✓ | | ✓ | ✓ | | | ✓ |
| `dates` | range | range | range | range | issue date | date | range |
| `url` | | ✓ | | | ✓ | | ✓ |
| `description` | | | | | | ✓ | |
| `bullets` | ✓ | ✓ | ✓ | ✓ | | | ✓ |

Entries also have `start`, `end` and `is_current` (raw `2024` or `2024-06`
values), `tags`, and `extra`: the item's original fields, such as
`entry.extra.grade` for education or `entry.extra.credential_id` for a
certification. `dates` is already formatted, e.g. `May 2023 -- Present`.

A skills section has `groups`, each with a `category` (may be empty) and a list
of `skills` names.

Because every section has the same shape, one loop draws them all, including
custom sections with any title and any number of items:

```latex
<% for section in sections %>
\section*{<< section.title >>}
<% if section.kind == "entries" %>
<% for entry in section.entries %>
\textbf{<< entry.title >>}<% if entry.subtitle %>, << entry.subtitle >><% endif %>
\hfill << entry.dates >>\par
<% if entry.bullets %>
\begin{itemize}
<% for bullet in entry.bullets %>
  \item << bullet >>
<% endfor %>
\end{itemize}
<% endif %>
<% endfor %>
<% elif section.kind == "skills" %>
<% for group in section.groups %>
<% if group.category %>\textbf{<< group.category >>}: <% endif %><< group.skills | join(", ") >>\par
<% endfor %>
<% else %>
<< section.text >>
<% endif %>
<% endfor %>
```

Don't write a separate block per custom section name: the user's section
names are theirs to choose.

## Escaping

Every `<< value >>` is escaped for LaTeX, so `50% & C#` prints as typed and a
profile can never inject LaTeX commands. Empty values print nothing.

- `<< url | url >>`: a URL for `\href`'s first argument. Only `http`, `https`
  and `mailto` URLs pass; `%` and `#` are escaped for `\href`. Anything else,
  such as `javascript:`, comes out as plain escaped text.
- `<< href(url, label) >>`: a whole `\href{url}{label}` link. If the URL is not
  allowed, only the escaped label is printed, with no link. Prefer this to
  writing `\href` yourself. For an email: `<< href("mailto:" ~ profile.email, profile.email) >>`.
- `<< value | date >>`: formats a raw `2024-06` date with the manifest's labels.
- `<< value | raw >>`: prints the value without escaping.

**`|raw` is only for text you wrote in the template itself, never for profile
fields or anything else a user typed.** Raw profile text could run any LaTeX
command in the compiler.
