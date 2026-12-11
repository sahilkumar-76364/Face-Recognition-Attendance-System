import cv2
import os
import pickle
import numpy as np


def train_model():
    # Project directory
    base = os.path.dirname(os.path.abspath(__file__))

    # Data and model directories
    data_dir = os.path.join(base, "data")
    model_dir = os.path.join(base, "models")

    os.makedirs(model_dir, exist_ok=True)

    # Local Haar Cascade file
    cascade_path = os.path.join(
        base,
        "haarcascade_frontalface_default.xml"
    )

    # Check cascade file
    if not os.path.exists(cascade_path):
        print()
        print("ERROR: Face detection file not found!")
        print(cascade_path)
        print()
        return

    # Load Haar Cascade
    detector = cv2.CascadeClassifier(cascade_path)

    if detector.empty():
        print()
        print("ERROR: Could not load Haar Cascade!")
        print(cascade_path)
        print()
        return

    # Check data directory
    if not os.path.exists(data_dir):
        print("ERROR: Data folder does not exist.")
        return

    print()
    print("========================================")
    print("           MODEL TRAINING")
    print("========================================")
    print()

    faces = []
    ids = []
    label_names = {}

    # Give every student folder a numeric ID
    student_folders = sorted([
        folder
        for folder in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, folder))
    ])

    if not student_folders:
        print("ERROR: No student folders found in data folder.")
        return

    current_id = 0

    for folder in student_folders:

        folder_path = os.path.join(data_dir, folder)

        print(f"Processing student: {folder}")

        label_names[current_id] = folder

        image_files = [
            filename
            for filename in os.listdir(folder_path)
            if filename.lower().endswith(
                (".jpg", ".jpeg", ".png")
            )
        ]

        image_count = 0

        for filename in image_files:

            image_path = os.path.join(
                folder_path,
                filename
            )

            # Read image
            image = cv2.imread(image_path)

            if image is None:
                print(f"Could not read: {image_path}")
                continue

            # Convert to grayscale
            gray = cv2.cvtColor(
                image,
                cv2.COLOR_BGR2GRAY
            )

            # Detect face
            detected_faces = detector.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(80, 80)
            )

            if len(detected_faces) == 0:
                print(f"  No face found: {filename}")
                continue

            # Add detected face(s)
            for (x, y, w, h) in detected_faces:
                face = gray[
                       y:y + h,
                       x:x + w
                       ]

                faces.append(face)
                ids.append(current_id)

                image_count += 1

        print(f"  Faces collected: {image_count}")
        print()

        current_id += 1

    # Check if faces were found
    if len(faces) == 0:
        print("ERROR: No faces were found in the training images.")
        print("Please capture student photos again.")
        return

    print("Total training faces:", len(faces))
    print("Students:", len(label_names))
    print()

    # Create LBPH recognizer
    recognizer = cv2.face.LBPHFaceRecognizer_create()

    print("Training model...")

    recognizer.train(
        faces,
        np.array(ids)
    )

    # Save trained model
    trainer_path = os.path.join(
        model_dir,
        "trainer.yml"
    )

    recognizer.write(trainer_path)

    # Save labels
    labels_path = os.path.join(
        model_dir,
        "labels.pickle"
    )

    with open(labels_path, "wb") as f:
        pickle.dump(label_names, f)

    print()
    print("========================================")
    print("        TRAINING COMPLETED")
    print("========================================")
    print()
    print("Model saved:")
    print(trainer_path)
    print()
    print("Labels saved:")
    print(labels_path)
    print()


if __name__ == "__main__":
    train_model()