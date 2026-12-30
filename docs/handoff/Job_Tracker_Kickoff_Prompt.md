Build me a job-search tracker: a signed-in web app that helps one person run a job search from first save to signed offer. Make it as polished as my Integrity Console and build it the same way.

Read the attached standards document, "Design and Build Standards for Mark's Web Apps" (App_Design_and_Build_Standards.md), in full before doing anything else. On this computer it is at C:\Users\markc\Downloads\ukraine\docs\handoff\App_Design_and_Build_Standards.md, with a copy in my Google Drive. It records the console's exact design tokens, components, motion, chart rules, accessibility, testing and the way I work. Treat it as the spec for look, feel and engineering. Section 16 is a proposal for this tracker; section 18 lists what I don't want. You may read the console source files listed in section 17 to copy design and infrastructure patterns. Never open the files that section tells you to avoid.

Work in this folder. If it is empty, scaffold the project here.

Step 1: plan, then stop.
Before writing code, give me:
- The feature scope for a first version (MVP) and what you would leave for later, using section 16 as the starting point.
- The data model (tables, key fields, relationships) and the API endpoints.
- The pages in the sidebar, grouped as in the console.
- The new app's name, its logo mark, and the two decorative identity colors that replace the console's blue and yellow stripe, with a one-line reason for each choice.
- Your questions, batched into one list. At minimum, ask: is this for me or for someone else; one user or several; local only or hosted later; any integrations (email, calendar) or none; the default follow-up interval; whether to include sample data.
Then wait for my answers.

Step 2 onward: build in gates.
Gate 1 is the scaffold and the shell: tokens, fonts, light and dark themes, sidebar and mobile drawer, header, command palette, sign-in and sign-up, and the dev seed account. Gate 2 is the core loop: add, edit and move applications, the pipeline board, the applications table and the application file. Gate 3 is follow-ups, interviews, documents and contacts. Gate 4 is the overview, insights and exports. Gate 5 is full verification against the production build.

At each gate, stop and report what works, the commands you ran, the test results as "N passed, 0 failed", screenshots in both themes and the single next command. Keep docs/PROJECT_STATE.md current so a new session can resume cold. Commit locally at each gate. Don't push anywhere, and don't put AI attribution in commit messages.

Hard rules:
1. A feature is done only when I can sign in at http://localhost:3000 and reach it from the sidebar.
2. Never invent a number, salary or statistic. Label where every number came from, and show n beside every rate.
3. Status always appears as an icon and a word, never color alone.
4. Everything honors reduced motion and works on a phone with no sideways scrolling.
5. Never put credentials in code, logs, chat or commits.
6. Use American spelling and plain labels.
7. Add no paid services, deployments or extra infrastructure unless I ask.
8. This is Windows PowerShell: use npm.cmd and npx.cmd.
9. Next.js 16 differs from what you may remember. Read node_modules/next/dist/docs before writing routing, caching or config code.
