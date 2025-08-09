from pytube import YouTube

def download_youtube_video(url, output_path=None):
    """
    Downloads a YouTube video to the specified path.

    Args:
        url (str): The URL of the YouTube video.
        output_path (str, optional): The directory where the video will be saved.
        If None, it defaults to the current working directory.
    """
    try:
        yt = YouTube(url)
        # Select the highest resolution stream available
        stream = yt.streams.get_highest_resolution()
        
        print(f"Downloading: {yt.title}")
        stream.download(output_path=output_path)
        print("Download complete!")
    except Exception as e:
        print(f"An error occurred: {e}")
# Example usage:
video_url = "https://www.youtube.com/watch?v=0tvuBlueA9c&ab_channel=LIUBCHENKO" # Replace with your desired YouTube video URL
download_youtube_video(video_url,output_path="video_sample.mp4")

# To download to a specific directory:
# download_youtube_video(video_url, output_path="/path/to/your/downloads") 