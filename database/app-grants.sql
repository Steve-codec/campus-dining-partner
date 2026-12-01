REVOKE ALL PRIVILEGES ON `campus\_dining\_partner`.* FROM 'campus_app'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `campus\_dining\_partner`.* TO 'campus_app'@'%';
