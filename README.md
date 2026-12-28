# To-Do List Web App
## Warm-Up Exercise - The Problem Crushers

## Live URL

https://problem-crushers-todolist.streamlit.app/

## Repository

https://github.com/The-Problem-Crushers/Todo_List

## Demo Video (Optional, max 3 min)

https://youtube.com/shorts/fgnY9O_R-u8?si=9a3KZeA7dmtf9EHF

## Test Account for Judges

Use this account to start straight away.
It has at least one list, with a mix
of done and open items.

Email: judge@test.com
Password: Demo1234

Do NOT delete this account.
Do NOT change its password before judging.

If the account does not work, judges
can also sign up with their own email.
Signup takes 30 seconds.

---

## 1. What Was Built

A simple to-do list web app
with user accounts.

A first-time user can:
- Sign up
- Create a list
- Tick off an item
- Without instructions

### Authentication

- Sign up with name, email, password
- Log in and log out
- Session persists across page refreshes
- Session ends on logout or after 7 days
- Signed-out visitors see only login page
- Signed-out visitors cannot reach any list data
- Clear errors for:
    - Wrong credentials
    - Duplicate account
    - Empty fields

### Lists

- Create a new list with a name
- Rename a list
- Delete a list, with confirmation step
- User sees all of their own lists
- User sees only their own lists

### Items

- Add an item to a list
- Edit an item's text
- Mark item done, and mark it not done again
- Done items are struck through
- Done items move to the bottom
- Delete an item
- Each list shows how many items are open

### Data

- All lists and items are stored on server
- Not only in the browser
- Data is in MongoDB Atlas
- A user on a different browser or device
- Sees the same lists and items
- One user can never read or change
- Another user's data
- This holds even if URL is edited

### Stretch Goals Done

Done, only after core app worked:

- Due dates on items
- Overdue items highlighted in red
- Filter a list by All, Open, Done
- Clear completed button

Not done:

- Drag and drop reorder
- Password reset by email
- Sign-in with Google or GitHub
- Share a list with another user
- Automated tests in CI
- Accessibility: full keyboard + screen reader
- Dark mode

---

## 2. Stack and Hosting Used

### Stack

- Language: Python 3.11+
- UI: Streamlit
- Database: MongoDB Atlas, M0 Free
- Driver: PyMongo
- Passwords: bcrypt
- Sessions: Random token, SHA-256 hash in DB
- Version Control: Git + GitHub

### Hosting

- Hosting: Streamlit Cloud
- URL: Public HTTPS URL
- No install needed for judges
- App stays up through judging period

### Security

- Passwords never stored in plain text
- Passwords hashed with bcrypt, cost 12
- Secrets and API keys kept out of repo
- MONGO_URI only in Secrets, never in code
- All traffic over HTTPS, via Streamlit Cloud
- Every list and item query filters by owner_id

### Responsive

- Usable on phone screen
- Usable on desktop browser
- Streamlit wide layout, sidebar collapses on phone

### Code Structure


app.py
  Entry point. Routing + session restore.

config/db_config.py
  Only file with MongoClient.

models/
  user_model.py - users + sessions
  list_model.py - lists
  item_model.py - items

controllers/
  auth_controller.py
  list_controller.py
  item_controller.py

views/
  auth_view.py
  dashboard_view.py
  components.py

services/
  security.py - bcrypt, validation
  audit.py - audit logs

## 3. How To Run It Locally

### 3.1 Prerequisites
* Python 3.11+ (confirm with `python --version` or `python3 --version`)
* Git (confirm with `git --version`)
* Free MongoDB Atlas account
* GitHub account

### 3.2 Clone and Install

git clone ADD_YOUR_REPO_URL
cd ADD_YOUR_REPO_FOLDER
python -m venv venv

source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

### 3.3 Create MongoDB connection string
MONGO_URI = "mongodb+srv://YOUR_USER:YOUR_PASS@YOUR_CLUSTER.xxx.mongodb.net/todo_app?retryWrites=true&w=majority"

### 3.4 run locally:

streamlit run app.py


## 4. Known Issues
Please read this before judging. These are known limitations, not missed bugs.

### 4.1 Session Restoration
* Tokens expire after 7 days and are revoked upon logout.
* **Risk:** If a user shares their active URL, another person could access that session until logout or expiry. *(Production fix: `HttpOnly` cookie).*

### 4.2 No password reset or OAuth
* Forgot password, email reset, and sign-in with Google/GitHub are not implemented.
* If a judge forgets a password, they can sign up with a new email or use the test account provided above.

### 4.3 No list sharing
* Lists are private to a single user and cannot be shared. *(Stretch goal, not required).*

### 4.4 No drag-and-drop reorder
* Items sort automatically by: Open status first, due date, and creation date. *(Stretch goal, not required).*

### 4.5 MongoDB Error 8000
If you run locally and encounter `Error 8000` (Authentication failed):
* Check **Atlas -> Database Access** to verify the username and password contain no special characters (`@ # / ? % :`).
* Check **Atlas -> Network Access** to verify `0.0.0.0/0` is whitelisted, wait 1 minute, and reboot the app.

### 4.6 Free-tier cold starts
* Both Streamlit Cloud and MongoDB Atlas M0 sleep after periods of inactivity.
* The first load after idle time can take 15–45 seconds while the container wakes up and opens the database connection. Refresh once if the first request times out.

### 4.7 Full-script reruns and single-tab state
* Every button click or checkbox toggle triggers a Streamlit script rerun, which can cause a brief flicker on slow mobile connections.
* Changes made in one browser tab do not push live to another open tab until you interact with or refresh the second tab.

### 4.8 No undo for deleted items or cleared completed tasks
* Deleting a list asks for confirmation, but deleting a single item or clicking **Clear Completed** removes the records from MongoDB immediately with no undo toast or trash bin.


### 4.9 Requires an active internet connection
* Because lists and items live in MongoDB Atlas rather than browser storage, the app cannot create or edit items offline.

