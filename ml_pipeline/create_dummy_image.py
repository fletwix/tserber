import os
from PIL import Image

def generate_dummy_image():
    # Make sure relative output directory exists
    os.makedirs(os.path.join(os.path.dirname(__file__), "raw_data"), exist_ok=True)
    
    # Create a dummy image
    img = Image.new('RGB', (224, 224), color = 'red')
    img.save(os.path.join(os.path.dirname(__file__), "raw_data", "dummy.png"))
    print("Created dummy.png in ml_pipeline/raw_data/")

if __name__ == "__main__":
    generate_dummy_image()
