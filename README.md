Face Recognition Based Attendance System

A Python-based Face Recognition Attendance Management System that automates student attendance using OpenCV, Local Binary Patterns Histograms (LBPH), Flask, and SQLite.

The system uses facial recognition to identify registered students and helps manage attendance records through a web-based interface.

Project Overview

The Face Recognition Based Attendance System is designed to simplify and automate the traditional attendance process. It captures student facial data, trains a recognition model using the LBPH algorithm, and uses face recognition to assist in attendance marking.

The project combines Python-based computer vision with a Flask web application to provide student management and attendance-related functionality.

Features

Face Detection
Face Training
Real-Time Face Recognition.
Attendance Management
Student Management
Attendance Reports
Web-Based Interface

Project Structure

Face-Recognition-Attendance-System/
│
├── app.py
├── capture.py
├── database.py
├── recognize.py
├── train.py
│
├── haarcascade_frontalface_default.xml
├── requirements.txt
├── .gitignore
├── README.md
│
└── templates/
    ├── attendance.html
    ├── base.html
    ├── index.html
    ├── register.html
    ├── reports.html
    ├── student_detail.html
    ├── students.html
    ├── train.html
    └── trash.html

Installation and Setup

1. Clone the Repository

 git clone https://github.com/sahilkumar-76364/Face-Recognition-Attendance-System.git

2. Create a Virtual Environment

  python -m venv venv

3.Install Dependencies

  pip install -r requirements.txt

Requirements

Python 3.10 or compatible version

Webcam

Windows/Linux operating system

Required Python libraries listed in requirements.txt

Technologies Used



Python      -  Backend programming

Flask      -   Web application framework

OpenCV    -    Face detection and recognition

LBPH     -     Face recognition algorithm

NumPy   -      Numerical operations

SQLite -      Database management

CSV   -       Attendance record storage

HTML-         Frontend development


This project uses the Local Binary Patterns Histograms (LBPH) algorithm for face recognition.

LBPH works by:

Converting facial images into grayscale.

Dividing images into small local regions.

Extracting Local Binary Pattern features.

Creating histograms from the extracted features.

Comparing the trained facial patterns with the captured face to identify a registered student.
