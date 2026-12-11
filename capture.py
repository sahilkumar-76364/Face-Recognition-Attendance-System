import cv2
import os
import argparse


def capture_images(student_name, folder, num_images=15):
    # Project folder
    base = os.path.dirname(os.path.abspath(__file__))

    # Where student photos will be saved
    save_dir = os.path.join(base, "data", folder)
    os.makedirs(save_dir, exist_ok=True)

    # Local Haar Cascade file
    cascade_path = os.path.join(
        base,
        "haarcascade_frontalface_default.xml"
    )

    # Check that cascade file exists
    if not os.path.exists(cascade_path):
        print()
        print("ERROR: Face detection file not found!")
        print()
        print("Expected file:")
        print(cascade_path)
        print()
        print("Please put haarcascade_frontalface_default.xml")
        print("inside your pythonattendancev1 project folder.")
        return

    # Load face detector
    cascade = cv2.CascadeClassifier(cascade_path)

    if cascade.empty():
        print()
        print("ERROR: Could not load face detection file!")
        print(cascade_path)
        print()
        return

    # Open webcam
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print()
        print("ERROR: Could not open webcam.")
        print()
        print("Check that:")
        print("1. Your webcam is connected.")
        print("2. No other application is using the webcam.")
        print("3. Windows camera permission is enabled.")
        print()
        return

    # Count already existing photos
    count = len([
        n for n in os.listdir(save_dir)
        if n.lower().endswith((".jpg", ".jpeg", ".png"))
    ])

    print()
    print("========================================")
    print("       STUDENT PHOTO CAPTURE")
    print("========================================")
    print(f"Student : {student_name}")
    print(f"Folder  : {save_dir}")
    print(f"Photos  : {count}/{num_images}")
    print()
    print("Press C = Capture photo")
    print("Press Q = Quit")
    print("========================================")
    print()

    while count < num_images:

        ret, frame = cap.read()

        if not ret:
            print("ERROR: Could not read frame from webcam.")
            break

        # Convert camera image to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Detect faces
        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(80, 80)
        )

        # Draw rectangle around detected faces
        for (x, y, w, h) in faces:
            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

        # Display student name and photo count
        cv2.putText(
            frame,
            f"{student_name} | Photos: {count}/{num_images}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )

        # Instructions
        cv2.putText(
            frame,
            "Press C to capture | Q to quit",
            (20, 65),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

        # Face detection status
        if len(faces) == 0:
            cv2.putText(
                frame,
                "No face detected",
                (20, 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 255),
                2
            )
        else:
            cv2.putText(
                frame,
                f"Face detected: {len(faces)}",
                (20, 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

        # Show camera window
        cv2.imshow("Student Photo Capture", frame)

        # Read keyboard
        key = cv2.waitKey(1) & 0xFF

        # Capture photo
        if key == ord("c"):

            if len(faces) == 0:
                print("No face detected. Please look at the camera and try again.")
                continue

            # Save the frame
            path = os.path.join(
                save_dir,
                f"{folder}_{count}.jpg"
            )

            success = cv2.imwrite(path, frame)

            if success:
                print(f"Saved photo {count + 1}/{num_images}: {path}")
                count += 1
            else:
                print("ERROR: Could not save photo.")

        # Quit
        elif key == ord("q"):
            print("Capture stopped by user.")
            break

    # Release camera
    cap.release()

    # Close OpenCV windows
    cv2.destroyAllWindows()

    print()
    print("========================================")
    print(f"Captured {count} images for {student_name}")
    print("========================================")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Capture student face photos"
    )

    parser.add_argument(
        "--name",
        required=True,
        help="Student name"
    )

    parser.add_argument(
        "--folder",
        required=True,
        help="Student folder name"
    )

    parser.add_argument(
        "--count",
        type=int,
        default=15,
        help="Number of photos to capture"
    )

    args = parser.parse_args()

    capture_images(
        args.name,
        args.folder,
        args.count
    )


if __name__ == "__main__":
    main()
