CREATE TABLE rooms (
 address TEXT NOT NULL, loginPort INTEGER NOT NULL, worldPort INTEGER NOT NULL,
 name TEXT NOT NULL, owner TEXT NOT NULL, expires INTEGER NOT NULL,
 PRIMARY KEY(address,loginPort,worldPort)
);
