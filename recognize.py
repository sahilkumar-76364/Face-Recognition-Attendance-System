import cv2
import os
import pickle
from datetime import datetime

from database import mark_attendance


def recognize_faces():
    # Project directory
    base = os.path.dirname(os.path.abspath(__file__))

    # Model paths
    trainer_path = os.path.join(
        base,
        "models",
        "trainer.yml"
    )

    labels_path = os.path.join(
        base,
        "models",
        "labels.pickle"
    )

    # Local Haar Cascade
    cascade_path = os.path.join(
        base,
        "haarcascade_frontalface_default.xml"
    )

    # Check files
    if not os.path.exists(cascade_path):
        print()
        print("ERROR: Face detection file not found!")
        print(cascade_path)
        print()
        return

    if not os.path.exists(trainer_path):
        print()
        print("ERROR: Trained model not found!")
        print(trainer_path)
        print()
        print("Please train the model first.")
        print()
        return

    if not os.path.exists(labels_path):
        print()
        print("ERROR: labels.pickle not found!")
        print(labels_path)
        print()
        print("Please train the model first.")
        print()
        return

    # Load Haar Cascade
    cascade = cv2.CascadeClassifier(cascade_path)

    if cascade.empty():
        print()
        print("ERROR: Could not load Haar Cascade!")
        print(cascade_path)
        print()
        return

    # Load LBPH recognizer
    recognizer = cv2.face.LBPHFaceRecognizer_create()

    recognizer.read(trainer_path)

    # Load labels
    with open(labels_path, "rb") as f:
        labels = pickle.load(f)

    # Open webcam
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print()
        print("ERROR: Could not open webcam.")
        print()
        return

    print()
    print("========================================")
    print("          FACE RECOGNITION")
    print("========================================")
    print()
    print("Camera started.")
    print("Press Q to stop.")
    print()

    while True:

        ret, frame = cap.read()

        if not ret:
            print("Could not read camera frame.")
            break

        # Convert to grayscale
        gray = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2GRAY
        )

        # Detect faces
        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(80, 80)
        )

        for (x, y, w, h) in faces:

            face = gray[
                y:y + h,
                x:x + w
            ]

            try:
                label_id, confidence = recognizer.predict(face)

            except Exception as e:
                print("Recognition error:", e)
                continue

            # Convert LBPH confidence to approximate percentage
            confidence_percent = max(
                0,
                min(
                    100,
                    round(100 - confidence)
                )
            )

            # Check if label exists
            if label_id in labels:

                student_key = labels[label_id]

                # Higher confidence means better match
                if confidence_percent >= 50:

                    display_name = student_key

                    # Mark attendance
                    try:
                        mark_attendance(
                            student_key,
                            confidence_percent
                        )
                    except Exception as e:
                        print(
                            "Attendance database error:",
                            e
                        )

                    text = (
                        f"{display_name} "
                        f"{confidence_percent}%"
                    )

                    text_color = (0, 255, 0)

                else:

                    display_name = "Unknown"

                    text = (
                        f"Unknown "
                        f"{confidence_percent}%"
                    )

                    text_color = (0, 0, 255)

            else:

                display_name = "Unknown"

                text = "Unknown"

                text_color = (0, 0, 255)

            # Draw face rectangle
            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                text_color,
                2
            )

            # Display name
            cv2.putText(
                frame,
                text,
                (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                text_color,
                2
            )

        # Display current date/time
        now = datetime.now().strftime(
            "%d-%m-%Y %H:%M:%S"
        )

        cv2.putText(
            frame,
            now,
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2
        )

        cv2.putText(
            frame,
            "Press Q to quit",
            (20, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

        # Show camera
        cv2.imshow(
            "Face Recognition - Attendance",
            frame
        )

        # Keyboard
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break

    # Release camera
    cap.release()

    # Close windows
    cv2.destroyAllWindows()

    print()
    print("Face recognition stopped.")
    print()


if __name__ == "__main__":
    recognize_faces()