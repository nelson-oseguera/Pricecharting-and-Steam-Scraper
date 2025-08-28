class VideoGame:
    def __init__(self, title, console, imageUrl, upc):
        self.title = title
        self.console = console
        self.imageUrl = imageUrl
        self.upc = upc

    def getTitle(self):
        return self.title
    def setTitle(self, title):
        self.title = title

    def getConsole(self):
        return self.console
    def setConsole(self, console):
        self.console = console

    def getImageUrl(self):
        return self.imageUrl
    def setImageUrl(self, imageUrl):
        self.imageUrl = imageUrl

    def getUpc(self):
        return self.upc
    def setUpc(self, upc):
        self.upc = upc

    def printVals(self):
        print("Title: {}\nConsole: {}\nImage URL: {}\nUPC: {}\n".format(
            self.title, self.console, self.imageUrl, self.upc))
