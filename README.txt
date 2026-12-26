APTECH TECHARENA - made by Eclipxor
1. Install Python 3 (python.org). Nothing else is needed.
2. Windows: double-click start.bat. Linux/Mac: python3 server.py
3. The window shows the student link, admin link and admin password.
4. Students must be on the same Wi-Fi/LAN. Allow Python on Private networks if Windows Firewall asks.
First run prints the superadmin password ONCE. Set ADMIN_PASSWORD to choose it.
Forgot it: delete users.json and restart (removes all admin accounts).
Excel: fill the Quiz sheet of Quiz_Template.xlsx (Example sheet is ignored).
Streak bonus: +100 per correct answer in a row, up to +300.
Scoring: 1st correct reply 1000, 2nd 900, ... minimum 500. Wrong = 0.
Scores are held in memory: download results before closing the server.
Superuser: network settings (port, listen IP, allowed network) are on the admin page. Delete network.json to reset.
Exam portal: /exam.html. Create student IDs, upload an exam (see Demo_Exam.xlsx), press Open.
Upgrading: keep your exams.json, questions.txt and users.json.
Use on a trusted classroom network only (plain HTTP), not on the internet.
