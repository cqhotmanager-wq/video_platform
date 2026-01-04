-- Database Schema for Video AI Platform
-- Updated with Video table decoupling

CREATE TABLE video (
    id UUID NOT NULL, 
    filename VARCHAR NOT NULL, 
    stored_filename VARCHAR NOT NULL, 
    file_path VARCHAR NOT NULL, 
    file_size INTEGER NOT NULL, 
    content_type VARCHAR NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);
CREATE INDEX ix_video_filename ON video (filename);

CREATE TABLE task (
    id UUID NOT NULL, 
    video_id UUID NOT NULL,
    language VARCHAR NOT NULL, 
    status VARCHAR NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    error_message VARCHAR, 
    PRIMARY KEY (id),
    FOREIGN KEY(video_id) REFERENCES video (id)
);

CREATE TABLE subtitle (
    id UUID NOT NULL, 
    task_id UUID NOT NULL, 
    format VARCHAR NOT NULL, 
    content TEXT, 
    file_path VARCHAR NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES task (id)
);

CREATE TABLE clip (
    id UUID NOT NULL, 
    task_id UUID NOT NULL, 
    title VARCHAR NOT NULL, 
    description VARCHAR, 
    start_time FLOAT NOT NULL, 
    end_time FLOAT NOT NULL, 
    importance FLOAT NOT NULL, 
    file_path VARCHAR NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(task_id) REFERENCES task (id)
);

CREATE TABLE script (
    id UUID NOT NULL, 
    input_text TEXT NOT NULL, 
    generated_content TEXT, 
    status VARCHAR NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);
